# Regenerate scripts/test_audio.wav (filler-laden speech via Windows TTS).
Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
$s.SetOutputToWaveFile((Join-Path $PSScriptRoot "test_audio.wav"))
$s.Speak("Um, so, hey team, I think we should, uh, we should probably move the deploy to Thursday. Also, um, three things to remember. First, update the docs. Second, uh, ping the QA folks. And third, don't forget the, um, the changelog.")
$s.Dispose()
Write-Host "wrote $(Join-Path $PSScriptRoot 'test_audio.wav')"
