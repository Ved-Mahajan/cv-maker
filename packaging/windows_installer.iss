; Inno Setup 6 script for CV Maker (Windows x64)
#ifndef MyAppVersion
  #define MyAppVersion "1.0.0"
#endif
#ifndef RepoRoot
  #define RepoRoot ".."
#endif

[Setup]
AppId={{8E6F52D3-4B19-4E3A-9C7F-51A9D4C21E08}
AppName=CV Maker
AppVersion={#MyAppVersion}
AppVerName=CV Maker {#MyAppVersion}
AppPublisher=CV Maker
DefaultDirName={autopf}\CV Maker
DefaultGroupName=CV Maker
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir={#RepoRoot}
OutputBaseFilename=CV_Maker-{#MyAppVersion}-windows-x64-setup
SetupIconFile={#RepoRoot}\packaging\cv-maker.ico
UninstallDisplayIcon={app}\cv-maker.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "{#RepoRoot}\dist\cv-maker\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\CV Maker"; Filename: "{app}\cv-maker.exe"
Name: "{autodesktop}\CV Maker"; Filename: "{app}\cv-maker.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\cv-maker.exe"; Description: "{cm:LaunchProgram,CV Maker}"; Flags: nowait postinstall skipifsilent
