; Inno Setup script for the Windows x64 Story Teller bundle.
#define MyAppName "Story Teller"
#define MyAppVersion "0.1.1"
#define MyAppPublisher "KomeOn"
#define MyAppURL "https://github.com/KomeOn/Story_Teller"

[Setup]
AppId={{1f45adec-df40-47b6-b5c0-b11ba63b9d62}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=admin
OutputDir={#SourcePath}\dist\installer
OutputBaseFilename=StoryTeller-Setup-x64-v{#MyAppVersion}
SetupIconFile={#SourcePath}\assets\story-teller.ico
UninstallDisplayIcon={app}\StoryTeller.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional shortcuts:"; Flags: unchecked

[Files]
Source: "{#SourcePath}\dist\StoryTeller\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\StoryTeller.exe"; WorkingDir: "{app}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\StoryTeller.exe"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\StoryTeller.exe"; Description: "Launch {#MyAppName}"; WorkingDir: "{app}"; Flags: postinstall nowait skipifsilent
