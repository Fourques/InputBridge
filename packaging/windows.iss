[Setup]
AppId={{82A62C38-45D3-4E2A-A177-A35D4314859C}
AppName=InputBridge Files QA
AppVersion={#AppVersion}
AppPublisher=InputBridge
AppPublisherURL=https://github.com/Fourques/InputBridge
DefaultDirName={localappdata}\Programs\InputBridge Files QA
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
UninstallDisplayIcon={app}\InputBridge.exe
Compression=lzma2/fast
SolidCompression=yes
OutputBaseFilename=InputBridge-{#AppVersion}-windows-x64-files-qa
WizardStyle=modern
DisableProgramGroupPage=yes
CloseApplications=no

[Files]
Source: "{#Tree}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{userprograms}\InputBridge Files QA"; Filename: "{app}\InputBridge.exe"
