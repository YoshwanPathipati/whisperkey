"""LLM post-processing of raw transcripts (Ollama local, or Claude/OpenAI API)."""
import logging
import os

import requests

log = logging.getLogger(__name__)

SYSTEM_PROMPT = """You clean up raw speech-to-text dictation. Rewrite the transcript into clean written text.

Rules:
- Remove filler words (um, uh, you know, like when used as filler), false starts, and immediate self-corrections — keep only the corrected version.
- Fix punctuation, capitalization, and obvious transcription errors.
- If the speech implies structure (a list of items, numbered steps, multiple distinct topics), format it with paragraphs or "- " bullet lines accordingly.
- If the user is clearly dictating code or a shell command, output just the code/command as plain text.
- Keep greetings, names, and sign-offs — do not drop them.
- Do not add information, do not answer questions contained in the transcript, do not summarize, do not translate. Preserve the speaker's meaning and wording otherwise.
- Output ONLY the cleaned text. Never begin with phrases like "Sure", "Here is", or "Cleaned text:". No quotes around the output, no commentary.

Example input:
um so quick update the uh the migration is done and uh two follow-ups first re-run the benchmarks and second uh close out the old tickets

Example output:
Quick update: the migration is done. Two follow-ups:
- Re-run the benchmarks
- Close out the old tickets"""

TONE_HINTS = {
    "casual": "Target: a chat message (Slack/Teams). Keep it conversational and light; contractions are fine.",
    "formal": "Target: professional writing (email/document). Use complete sentences and a polished, professional tone.",
    "technical": "Target: a code editor or terminal. Stay literal and precise; do not reword technical terms, identifiers, or commands.",
}


class CleanupError(Exception):
    pass


_PREAMBLE_MARKERS = ("sure", "here is", "here's", "cleaned text", "certainly", "of course")


def _strip_preamble(out: str) -> str:
    """Small local models occasionally prepend chatter despite the prompt.
    Drop a first line that looks like a preamble rather than content."""
    lines = out.split("\n", 1)
    if len(lines) == 2:
        first = lines[0].strip().lower()
        if first.endswith(":") and any(first.startswith(m) for m in _PREAMBLE_MARKERS):
            return lines[1].strip()
    return out


def clean(transcript: str, cfg, tone: str | None = None) -> str:
    """Run the transcript through the configured LLM. Returns the transcript
    unchanged if cleanup is disabled; raises CleanupError on backend failure."""
    if not cfg["cleanup_enabled"] or not transcript.strip():
        return transcript

    system = SYSTEM_PROMPT
    if tone and cfg["tone_by_app"] and tone in TONE_HINTS:
        system += "\n\n" + TONE_HINTS[tone]

    backend = cfg["llm_backend"]
    if backend == "ollama":
        out = _ollama(transcript, system, cfg)
    elif backend == "anthropic":
        out = _anthropic(transcript, system, cfg)
    elif backend == "openai":
        out = _openai(transcript, system, cfg)
    else:
        raise CleanupError(f"unknown llm backend: {backend}")
    out = _strip_preamble(out)
    return out if out else transcript


def _ollama(text, system, cfg):
    try:
        r = requests.post(
            f"{cfg['ollama_url']}/api/chat",
            json={
                "model": cfg["ollama_model"],
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": text},
                ],
                "stream": False,
                "options": {"temperature": 0.2},
            },
            timeout=cfg["llm_timeout_seconds"],
        )
        r.raise_for_status()
        return r.json()["message"]["content"].strip()
    except (requests.RequestException, KeyError) as e:
        raise CleanupError(f"Ollama request failed: {e}") from e


def _anthropic(text, system, cfg):
    api_key = os.environ.get(cfg["anthropic_api_key_env"], "")
    if not api_key:
        raise CleanupError(f"set {cfg['anthropic_api_key_env']} to use the Claude backend")
    try:
        import anthropic
    except ImportError as e:
        raise CleanupError("pip install anthropic to use the Claude backend") from e
    try:
        client = anthropic.Anthropic(api_key=api_key, timeout=float(cfg["llm_timeout_seconds"]))
        response = client.messages.create(
            model=cfg["anthropic_model"],
            max_tokens=2048,
            system=system,
            messages=[{"role": "user", "content": text}],
        )
        if response.stop_reason == "refusal":
            log.warning("Claude declined the cleanup request; using raw transcript")
            return text
        return next(
            (b.text for b in response.content if b.type == "text"), text
        ).strip()
    except anthropic.APIError as e:
        raise CleanupError(f"Claude request failed: {e}") from e


def _openai(text, system, cfg):
    api_key = os.environ.get(cfg["openai_api_key_env"], "")
    if not api_key:
        raise CleanupError(f"set {cfg['openai_api_key_env']} to use the OpenAI backend")
    try:
        r = requests.post(
            "https://api.openai.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {api_key}"},
            json={
                "model": cfg["openai_model"],
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": text},
                ],
                "temperature": 0.2,
            },
            timeout=cfg["llm_timeout_seconds"],
        )
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"].strip()
    except (requests.RequestException, KeyError, IndexError) as e:
        raise CleanupError(f"OpenAI request failed: {e}") from e
