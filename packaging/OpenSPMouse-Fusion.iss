#ifndef AppVersion
  #error AppVersion must be supplied by Build-FusionInstaller.ps1.
#endif
#ifndef StageDir
  #error StageDir must be supplied by Build-FusionInstaller.ps1.
#endif

[Setup]
AppId=OpenSPMouse.FusionAddIn
AppName=OpenSPMouse Fusion Add-In
AppVersion={#AppVersion}
AppPublisher=OpenSPMouse contributors
DefaultDirName={code:GetFusionAddInDir}
DefaultGroupName=OpenSPMouse Fusion Add-In
DisableDirPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64os
ArchitecturesInstallIn64BitMode=x64os
MinVersion=10.0
OutputDir=..\artifacts\installer
OutputBaseFilename=OpenSPMouseFusion-{#AppVersion}-win-x64
Compression=lzma2
SolidCompression=yes
LicenseFile=..\LICENSE
InfoBeforeFile=Fusion-setup.txt

[Files]
Source: "{#StageDir}\OpenSPMouseFusion\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#StageDir}\build-manifest.json"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#StageDir}\LICENSE-FUSION.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#StageDir}\FUSION-EXCEPTION.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#StageDir}\Fusion-setup.txt"; DestDir: "{app}"; Flags: ignoreversion

[UninstallDelete]
Type: filesandordirs; Name: "{app}\__pycache__"
Type: files; Name: "{app}\OpenSPMouseFusion.worker.log"

[Code]
function GetFusionAddInDir(Param: String): String;
var
  ModernBase, LegacyBase: String;
begin
  ModernBase := ExpandConstant('{userappdata}\Autodesk\Autodesk Fusion\API\AddIns');
  LegacyBase := ExpandConstant('{userappdata}\Autodesk\Autodesk Fusion 360\API\AddIns');
  if DirExists(ModernBase) then
    Result := ModernBase + '\OpenSPMouseFusion'
  else if DirExists(LegacyBase) then
    Result := LegacyBase + '\OpenSPMouseFusion'
  else
    Result := ModernBase + '\OpenSPMouseFusion';
end;

function InitializeSetup(): Boolean;
var
  CombinedKey, OwnKey, AddInDir: String;
  ProcessCheckCode: Integer;
begin
  Result := False;
  CombinedKey := 'Software\Microsoft\Windows\CurrentVersion\Uninstall\OpenSPMouse.PersonalFusion_is1';
  if RegKeyExists(HKCU, CombinedKey) or RegKeyExists(HKLM, CombinedKey) then
  begin
    MsgBox('Uninstall OpenSPMouse Personal before installing the separate Fusion add-in. The two installers manage the same add-in folder.', mbError, MB_OK);
    Exit;
  end;
  OwnKey := 'Software\Microsoft\Windows\CurrentVersion\Uninstall\OpenSPMouse.FusionAddIn_is1';
  AddInDir := GetFusionAddInDir('');
  if DirExists(AddInDir) and not (RegKeyExists(HKCU, OwnKey) or RegKeyExists(HKLM, OwnKey)) then
  begin
    MsgBox('An OpenSPMouseFusion folder already exists outside this installer. Back it up and move it out of Fusion''s AddIns folder before installing, so uninstall cannot remove its files.', mbError, MB_OK);
    Exit;
  end;
  if Exec(ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe'),
      '-NoProfile -Command "if (Get-Process -Name Fusion360 -ErrorAction SilentlyContinue) { exit 9 } else { exit 0 }"',
      '', SW_HIDE, ewWaitUntilTerminated, ProcessCheckCode) and
      (ProcessCheckCode = 9) then
  begin
    MsgBox('Close Autodesk Fusion before installing the add-in, then run setup again. The add-in files must not change while Fusion is running.', mbError, MB_OK);
    Exit;
  end;
  Result := True;
end;

function InitializeUninstall(): Boolean;
var
  ProcessCheckCode: Integer;
begin
  Result := True;
  if Exec(ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe'),
      '-NoProfile -Command "if (Get-Process -Name Fusion360 -ErrorAction SilentlyContinue) { exit 9 } else { exit 0 }"',
      '', SW_HIDE, ewWaitUntilTerminated, ProcessCheckCode) and
      (ProcessCheckCode = 9) then
  begin
    MsgBox('Close Autodesk Fusion before uninstalling this add-in, then run the uninstaller again.', mbError, MB_OK);
    Result := False;
  end;
end;
