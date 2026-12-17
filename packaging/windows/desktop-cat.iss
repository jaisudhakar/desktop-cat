; Inno Setup script for Desktop Cat.
;   iscc /DAppVersion=1.0.0 packaging\windows\desktop-cat.iss
; Expects the PyInstaller output in dist\desktop-cat.

#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif

[Setup]
AppId={{6F1C2D3E-9B7A-4C55-8E21-DE5C47CA7A01}
AppName=Desktop Cat
AppVersion={#AppVersion}
AppVerName=Desktop Cat {#AppVersion}
AppPublisher=Desktop Cat
AppPublisherURL=https://github.com/jaisudhakar/desktop-cat
DefaultDirName={localappdata}\Programs\Desktop Cat
DefaultGroupName=Desktop Cat
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=..\..\dist
OutputBaseFilename=DesktopCat-Setup-{#AppVersion}
SetupIconFile=..\..\assets\icon.ico
UninstallDisplayIcon={app}\desktop-cat.exe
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
Name: "autostart"; Description: "Start Desktop Cat when I sign in"; GroupDescription: "Startup:"

[Files]
Source: "..\..\dist\desktop-cat\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Desktop Cat"; Filename: "{app}\desktop-cat.exe"
Name: "{group}\Uninstall Desktop Cat"; Filename: "{uninstallexe}"
Name: "{autodesktop}\Desktop Cat"; Filename: "{app}\desktop-cat.exe"; Tasks: desktopicon

[Registry]
; same value the app's own "Start at login" menu item writes
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "DesktopCat"; ValueData: """{app}\desktop-cat.exe"""; Flags: uninsdeletevalue; Tasks: autostart

[Run]
Filename: "{app}\desktop-cat.exe"; Description: "{cm:LaunchProgram,Desktop Cat}"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{cmd}"; Parameters: "/C taskkill /IM desktop-cat.exe /F"; Flags: runhidden; RunOnceId: "KillDesktopCat"

[UninstallDelete]
Type: filesandordirs; Name: "{app}"
