#define MyAppName "AI Arcade"
#ifndef MyAppVersion
  #define MyAppVersion "1.0.0"
#endif

[Setup]
AppId={{9C4B2E71-5A3D-4F8E-B6C1-7D2A9E0F3B58}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher=Muhammad Hariz
DefaultDirName={autopf}\AIArcade
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\dist
OutputBaseFilename=AIArcade-Setup-{#MyAppVersion}
SetupIconFile=icon.ico
UninstallDisplayIcon={app}\AIArcade.exe
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"

[Files]
Source: "..\dist\AIArcade\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[InstallDelete]
Type: filesandordirs; Name: "{app}\services"
Type: filesandordirs; Name: "{app}\pages"

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\AIArcade.exe"
Name: "{group}\{#MyAppName} settings"; Filename: "{app}\AIArcade.exe"; Parameters: "--setup"
Name: "{group}\Uninstall {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\AIArcade.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\AIArcade.exe"; Description: "Play {#MyAppName} now"; Flags: nowait postinstall skipifsilent

[Code]
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  DataDir: String;
begin
  if CurUninstallStep = usPostUninstall then
  begin
    DataDir := ExpandConstant('{userappdata}\AIArcade');
    if DirExists(DataDir) then
      if MsgBox('Also remove my data?' + #13#10 + #13#10 +
                'This deletes your accounts, saved games and settings (including your model key) from this computer.',
                mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
        DelTree(DataDir, True, True, True);
  end;
end;
