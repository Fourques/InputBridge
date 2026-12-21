[Setup]
AppId={{EA26FE14-89C8-42E2-A33C-0F9226381AD0}
AppName=InputBridge
AppVersion={#AppVersion}
AppPublisher=InputBridge
AppPublisherURL=https://fourques.github.io/InputBridge/
AppSupportURL=https://github.com/Fourques/InputBridge/issues
AppUpdatesURL=https://github.com/Fourques/InputBridge/releases
DefaultDirName={localappdata}\Programs\InputBridge
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
UninstallDisplayIcon={app}\InputBridge.exe
Compression=lzma2/fast
SolidCompression=yes
OutputBaseFilename=InputBridge-{#AppVersion}-windows-x64
WizardStyle=modern
SetupIconFile=..\assets\InputBridge.ico
VersionInfoDescription=InputBridge for Windows x64
DisableProgramGroupPage=yes
CloseApplications=no

[Files]
Source: "{#Tree}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{userprograms}\InputBridge"; Filename: "{app}\InputBridge.exe"
