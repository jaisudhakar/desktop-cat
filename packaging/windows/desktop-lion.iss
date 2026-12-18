; Inno Setup script for Desktop Lion, the lion edition of Desktop Cat.
;   iscc /DAppVersion=1.0.0 packaging\windows\desktop-lion.iss
; Expects the PyInstaller output in dist\desktop-lion.

#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif

[Setup]
AppId={{B3E7A9C1-4D2F-4F86-9A5B-7C1E0D2A4F12}
AppName=Desktop Lion
AppVersion={#AppVersion}
AppVerName=Desktop Lion {#AppVersion}
AppPublisher=Desktop Lion
AppPublisherURL=https://github.com/jaisudhakar/desktop-cat
DefaultDirName={localappdata}\Programs\Desktop Lion
DefaultGroupName=Desktop Lion
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=..\..\dist
OutputBaseFilename=DesktopLion-Setup-{#AppVersion}
SetupIconFile=..\..\assets\lion\icon.ico
UninstallDisplayIcon={app}\desktop-lion.exe
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=force

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"
Name: "autostart"; Description: "Start Desktop Lion when I sign in"; GroupDescription: "Startup:"

[Files]
Source: "..\..\dist\desktop-lion\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Desktop Lion"; Filename: "{app}\desktop-lion.exe"
Name: "{group}\Uninstall Desktop Lion"; Filename: "{uninstallexe}"
Name: "{autodesktop}\Desktop Lion"; Filename: "{app}\desktop-lion.exe"; Tasks: desktopicon

[Registry]
; same value the app's own "Start at login" menu item writes
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "DesktopLion"; ValueData: """{app}\desktop-lion.exe"""; Flags: uninsdeletevalue; Tasks: autostart

[Run]
Filename: "{app}\desktop-lion.exe"; Description: "{cm:LaunchProgram,Desktop Lion}"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{cmd}"; Parameters: "/C taskkill /IM desktop-lion.exe /F"; Flags: runhidden; RunOnceId: "KillDesktopLion"

[UninstallDelete]
Type: filesandordirs; Name: "{app}"
