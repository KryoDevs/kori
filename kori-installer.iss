#define MyAppName "Kori"
#define MyAppPublisher "Kryo"
#define KoriExe AddBackslash(SourcePath) + "dist\Kori.exe"
#define McpExe AddBackslash(SourcePath) + "dist\kori-mcp.exe"

; El instalador usa la versión incorporada en los ejecutables, no un include temporal.
#if !FileExists(KoriExe) || !FileExists(McpExe)
  #error Faltan dist\Kori.exe o dist\kori-mcp.exe. En PowerShell, desde la carpeta de Kori, ejecuta .\compilar_instalador.ps1
#endif
#define MyAppVersion GetStringFileInfo(KoriExe, "ProductVersion")
#define MyAppFileVersion GetVersionNumbersString(KoriExe)
#if MyAppVersion == "" || MyAppFileVersion == "" || GetStringFileInfo(McpExe, "ProductVersion") != MyAppVersion || GetVersionNumbersString(McpExe) != MyAppFileVersion
  #error Los ejecutables no tienen versiones válidas e iguales. Ejecuta .\compilar_instalador.ps1 para reconstruirlos.
#endif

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
