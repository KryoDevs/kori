#define MyAppName "Kori"
#include "build\version.iss"
#define MyAppPublisher "Kryo"

[Setup]
AppId={{D517041E-E3B9-41DF-BF7B-2206AE330771}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
VersionInfoVersion={#MyAppFileVersion}
VersionInfoProductVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={localappdata}\Programs\Kori
DefaultGroupName=Kori
PrivilegesRequired=lowest
OutputDir=dist\installer
OutputBaseFilename=Kori-Setup
SetupIconFile=static\img\kori.ico
UninstallDisplayIcon={app}\Kori.exe
ArchitecturesAllowed=x64
ArchitecturesInstallIn64BitMode=x64
CloseApplications=yes
RestartApplications=no
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Tasks]
Name: "desktopicon"; Description: "Crear un acceso directo en el Escritorio"; GroupDescription: "Accesos directos:"; Flags: unchecked

[Files]
Source: "dist\Kori.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "dist\kori-mcp.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\Kori"; Filename: "{app}\Kori.exe"
Name: "{group}\Desinstalar Kori"; Filename: "{uninstallexe}"
Name: "{autodesktop}\Kori"; Filename: "{app}\Kori.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\Kori.exe"; Description: "Iniciar Kori"; Flags: postinstall nowait skipifsilent
