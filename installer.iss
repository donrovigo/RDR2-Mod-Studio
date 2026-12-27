#define MyAppName "RDR2 Mod Studio"
#define MyAppVersion "1.8.0"
#define MyAppPublisher "donrovigo"
#define MyAppURL "https://github.com/donrovigo/RDR2-Mod-Studio"
#define MyAppExeName "RDR2_ModStudio.exe"

[Setup]
AppId={{E6B17812-706E-4CB6-B549-E8CF7A4BF3B1}
CloseApplications=force
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}
DefaultDirName={localappdata}\Programs\RDR2 Mod Studio
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=dist_installer
OutputBaseFilename=RDR2_ModStudio_Setup_v{#MyAppVersion}
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
SetupIconFile=assets\app_icon.ico
UninstallDisplayIcon={app}\{#MyAppExeName}

[Languages]
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "dist\RDR2_ModStudio\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs; Excludes: "*.bak,*.bak_*,*.pyc,__pycache__"
Source: "tools\*"; DestDir: "{app}\tools"; Flags: ignoreversion recursesubdirs createallsubdirs; Permissions: users-readexec

[Registry]
Root: HKCU; Subkey: "Software\Classes\nxm"; ValueType: string; ValueName: ""; ValueData: "URL:Nexus Mod Protocol"; Flags: uninsdeletekey
Root: HKCU; Subkey: "Software\Classes\nxm"; ValueType: string; ValueName: "URL Protocol"; ValueData: ""
Root: HKCU; Subkey: "Software\Classes\nxm\DefaultIcon"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExeName}"",0"
Root: HKCU; Subkey: "Software\Classes\nxm\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExeName}"" ""%1"""

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent
Filename: "{app}\{#MyAppExeName}"; Flags: nowait; Check: WizardSilent

[Code]
function InitializeSetup(): Boolean;
var
  ResultCode: Integer;
begin
  Exec('taskkill.exe', '/F /IM RDR2_ModStudio.exe', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  Sleep(400);
  Result := True;
end;

// Permite qualquer lugar no PC, BLOQUEANDO APENAS Windows e Pasta do Jogo
function NextButtonClick(CurPageID: Integer): Boolean;
var
  TargetDir: string;
  WinDir: string;
begin
  Result := True;
  if CurPageID = wpSelectDir then
  begin
    TargetDir := Uppercase(WizardDirValue());
    WinDir := Uppercase(ExpandConstant('{win}'));

    // 1. Proibir pasta do Windows / System32
    if Pos(WinDir, TargetDir) = 1 then
    begin
      MsgBox('ERRO: Nao e permitido instalar dentro da pasta do Windows!', mbError, MB_OK);
      Result := False;
      Exit;
    end;

    // 2. Proibir dentro da pasta do proprio jogo RDR2
    if FileExists(WizardDirValue() + '\RDR2.exe') or
       (Pos('RED DEAD REDEMPTION 2', TargetDir) > 0) or
       (Pos('\LML', TargetDir) > 0) then
    begin
      MsgBox('ATENCAO: O RDR2 Mod Studio e um gerenciador externo e NAO deve ser instalado dentro da pasta do jogo!' + #13#10#13#10 +
             'Instale em qualquer outra pasta do seu computador (o Mod Studio detecta e gerencia a pasta do jogo sozinho).', mbCriticalError, MB_OK);
      Result := False;
      Exit;
    end;
  end;
end;
