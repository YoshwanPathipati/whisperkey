; Inno Setup script. Build with: iscc /DAppVersion=0.2.0 packaging\whisperkey.iss
; Expects the PyInstaller output in dist\WhisperKey.
#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif

[Setup]
AppId={{7B0E5B0C-5C5F-4B63-9C35-0B1D7F0F6A21}
AppName=WhisperKey
AppVersion={#AppVersion}
AppPublisher=Yoshwan Pathipati
AppPublisherURL=https://github.com/YoshwanPathipati/whisperkey
AppSupportURL=https://github.com/YoshwanPathipati/whisperkey/issues
; Per-user install: no admin prompt.
PrivilegesRequired=lowest
DefaultDirName={autopf}\WhisperKey
DisableProgramGroupPage=yes
DisableDirPage=yes
LicenseFile=..\LICENSE
OutputDir=..\dist
OutputBaseFilename=WhisperKey-Setup
Compression=lzma2
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
; Same named mutex as whisperkey/__main__.py, so setup asks to close a running copy.
AppMutex=WhisperKey_SingleInstance
UninstallDisplayIcon={app}\WhisperKey.exe

[Files]
Source: "..\dist\WhisperKey\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{autoprograms}\WhisperKey"; Filename: "{app}\WhisperKey.exe"

[Run]
Filename: "{app}\WhisperKey.exe"; Description: "Start WhisperKey"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: files; Name: "{userstartup}\WhisperKey.lnk"
