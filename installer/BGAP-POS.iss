#define MyAppName "BGAP POS"
#define MyAppVersion "6.9.0"
#define MyAppPublisher "BGAP POS"
#define MyAppExeName "BGAP-POS.exe"

[Setup]
AppId={{B6C0A6B7-5E1D-4D21-8F23-6A9F0C0A6000}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\BGAP POS
DefaultGroupName=BGAP POS
OutputDir=..\release
OutputBaseFilename=BGAP-POS-v6.9-Setup-{#MyArch}
Compression=lzma
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=admin
ArchitecturesAllowed=x86compatible x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
UninstallDisplayIcon={app}\{#MyAppExeName}

[Files]
Source: "..\dist\BGAP-POS\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\BGAP POS"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\BGAP POS"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "Buat shortcut Desktop"; GroupDescription: "Shortcut tambahan:"

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Jalankan BGAP POS"; Flags: postinstall nowait skipifsilent
