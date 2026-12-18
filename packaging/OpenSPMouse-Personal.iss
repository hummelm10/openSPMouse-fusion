#ifndef AppVersion
  #error AppVersion must be supplied by Build-PersonalInstaller.ps1.
#endif
#ifndef BundleDir
  #error BundleDir must be supplied by Build-PersonalInstaller.ps1.
#endif

[Setup]
AppId=OpenSPMouse.PersonalFusion
AppName=OpenSPMouse Personal
AppVersion={#AppVersion}
AppPublisher=OpenSPMouse contributors
DefaultDirName={localappdata}\Programs\OpenSPMouse Personal
DefaultGroupName=OpenSPMouse Personal
DisableDirPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64os
ArchitecturesInstallIn64BitMode=x64os
MinVersion=10.0
OutputDir=..\artifacts\installer
OutputBaseFilename=OpenSPMouse-{#AppVersion}-personal-win-x64
Compression=lzma2
SolidCompression=yes
SetupIconFile={#BundleDir}\assets\branding\openspmouse.ico
LicenseFile=..\LICENSE
InfoAfterFile=Personal-setup.txt
UninstallDisplayIcon={app}\OpenSPMouse.App.exe

[Files]
Source: "{#BundleDir}\OpenSPMouse\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#BundleDir}\FusionAddIn\OpenSPMouseFusion\*"; DestDir: "{code:GetFusionAddInDir}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#BundleDir}\build-manifest.json"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#BundleDir}\LICENSE-CORE.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#BundleDir}\LICENSE-FUSION.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#BundleDir}\FUSION-EXCEPTION.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#BundleDir}\LCD-setup.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#BundleDir}\lcd-setup\*"; DestDir: "{app}\lcd-setup"; Flags: ignoreversion
Source: "Personal-setup.txt"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\OpenSPMouse Personal"; Filename: "{app}\OpenSPMouse.App.exe"
Name: "{group}\Configure SpacePilot Pro LCD"; Filename: "{sys}\WindowsPowerShell\v1.0\powershell.exe"; Parameters: "-NoProfile -NoExit -ExecutionPolicy Bypass -File ""{app}\lcd-setup\SpacePilotPro-LcdSetup.ps1"" -Action Guide"
Name: "{group}\Restore SpacePilot Pro LCD driver"; Filename: "{sys}\WindowsPowerShell\v1.0\powershell.exe"; Parameters: "-NoProfile -NoExit -ExecutionPolicy Bypass -File ""{app}\lcd-setup\SpacePilotPro-LcdSetup.ps1"" -Action Remove"

[Run]
Filename: "{sys}\WindowsPowerShell\v1.0\powershell.exe"; Parameters: "-NoProfile -NoExit -ExecutionPolicy Bypass -File ""{app}\lcd-setup\SpacePilotPro-LcdSetup.ps1"" -Action Guide"; Description: "Configure SpacePilot Pro LCD (guided WinUSB setup)"; Flags: postinstall skipifsilent nowait

[Registry]
Root: HKCU; Subkey: "Software\OpenSPMouse Personal"; ValueType: string; ValueName: "FusionAddInDir"; ValueData: "{code:GetFusionAddInDir}"; Flags: uninsdeletevalue

[UninstallDelete]
Type: filesandordirs; Name: "{code:GetFusionAddInDir}\__pycache__"
Type: files; Name: "{code:GetFusionAddInDir}\OpenSPMouseFusion.worker.log"
Type: files; Name: "{localappdata}\OpenSPMouse\driver-state\before-zadig-*.json"; Check: ShouldDeleteDriverState
Type: dirifempty; Name: "{localappdata}\OpenSPMouse\driver-state"; Check: ShouldDeleteDriverState
Type: dirifempty; Name: "{localappdata}\OpenSPMouse"; Check: ShouldDeleteDriverState

[Code]
const
  FusionProbeScript = '$ErrorActionPreference=''Stop''; try { if (@(Get-Process | Where-Object { $_.ProcessName -eq ''Fusion360'' }).Count -gt 0) { exit 9 } else { exit 0 } } catch { exit 20 }';

var
  DeleteProfilesAfterUninstall: Boolean;
  AddInDirForUninstall: String;
  LcdRemovalSucceeded: Boolean;

function RequireFusionClosed(Operation: String): Boolean;
var
  ProbeCode: Integer;
begin
  Result := False;
  ProbeCode := -1;
  if not Exec(ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe'),
      '-NoProfile -NonInteractive -Command "' + FusionProbeScript + '"',
      '', SW_HIDE, ewWaitUntilTerminated, ProbeCode) then
  begin
    MsgBox('OpenSPMouse could not check whether Autodesk Fusion is running (Windows error ' + IntToStr(ProbeCode) + '). No add-in files were changed. Please retry.', mbError, MB_OK);
    Exit;
  end;
  if ProbeCode = 9 then
  begin
    MsgBox('Close Autodesk Fusion before ' + Operation + ' the add-in, then retry. The add-in files must not change while Fusion is running.', mbError, MB_OK);
    Exit;
  end;
  if ProbeCode <> 0 then
  begin
    MsgBox('OpenSPMouse could not verify that Autodesk Fusion is closed (process check exit code ' + IntToStr(ProbeCode) + '). No add-in files were changed. Please retry.', mbError, MB_OK);
    Exit;
  end;
  Result := True;
end;

function ShouldDeleteDriverState(): Boolean;
begin
  Result := LcdRemovalSucceeded and DeleteProfilesAfterUninstall;
end;

function GetFusionAddInDir(Param: String): String;
var
  ModernBase, LegacyBase, ExistingDir: String;
begin
  if AddInDirForUninstall <> '' then
  begin
    Result := AddInDirForUninstall;
    Exit;
  end;
  if RegQueryStringValue(HKCU, 'Software\OpenSPMouse Personal', 'FusionAddInDir', ExistingDir) and
      (ExistingDir <> '') then
  begin
    Result := ExistingDir;
    Exit;
  end;
  ModernBase := ExpandConstant('{userappdata}\Autodesk\Autodesk Fusion\API\AddIns');
  LegacyBase := ExpandConstant('{userappdata}\Autodesk\Autodesk Fusion 360\API\AddIns');
  if DirExists(ModernBase) then
    Result := ModernBase + '\OpenSPMouseFusion'
  else if DirExists(LegacyBase) then
    Result := LegacyBase + '\OpenSPMouseFusion'
  else
    Result := ModernBase + '\OpenSPMouseFusion';
end;

function IsOwnedAddInDir(Path, OwnedPath: String): Boolean;
begin
  Result := (OwnedPath <> '') and
    (CompareText(AddBackslash(Path), AddBackslash(OwnedPath)) = 0);
end;

function HasUnmanagedKnownAddInDir(OwnedPath: String): Boolean;
var
  ModernDir, LegacyDir: String;
begin
  ModernDir := ExpandConstant('{userappdata}\Autodesk\Autodesk Fusion\API\AddIns\OpenSPMouseFusion');
  LegacyDir := ExpandConstant('{userappdata}\Autodesk\Autodesk Fusion 360\API\AddIns\OpenSPMouseFusion');
  Result := (DirExists(ModernDir) and not IsOwnedAddInDir(ModernDir, OwnedPath)) or
    (DirExists(LegacyDir) and not IsOwnedAddInDir(LegacyDir, OwnedPath));
end;

function InitializeSetup(): Boolean;
var
  PluginUninstallKey, CoreUninstallKey, PersonalUninstallKey: String;
  OwnedDir: String;
begin
  PluginUninstallKey := 'Software\Microsoft\Windows\CurrentVersion\Uninstall\OpenSPMouse.FusionAddIn_is1';
  CoreUninstallKey := 'Software\Microsoft\Windows\CurrentVersion\Uninstall\OpenSPMouse.SpacePilotPro_is1';
  PersonalUninstallKey := 'Software\Microsoft\Windows\CurrentVersion\Uninstall\OpenSPMouse.PersonalFusion_is1';
  Result := not (RegKeyExists(HKCU, PluginUninstallKey) or
                RegKeyExists(HKLM, PluginUninstallKey) or
                RegKeyExists(HKCU, CoreUninstallKey) or
                RegKeyExists(HKLM, CoreUninstallKey));
  if not Result then
  begin
    MsgBox('A separate OpenSPMouse core or Fusion add-in package is installed. Uninstall it first, then run OpenSPMouse Personal setup again. This prevents duplicate processes and installers from claiming the same files.',
      mbError, MB_OK);
    Exit;
  end;
  OwnedDir := '';
  if RegKeyExists(HKCU, PersonalUninstallKey) or
      RegKeyExists(HKLM, PersonalUninstallKey) then
    RegQueryStringValue(HKCU, 'Software\OpenSPMouse Personal', 'FusionAddInDir', OwnedDir);
  if HasUnmanagedKnownAddInDir(OwnedDir) then
  begin
    MsgBox('An unmanaged OpenSPMouseFusion folder exists in one of Fusion''s standard AddIns locations. Back up and move every folder not owned by this installer out of both the Autodesk Fusion and Autodesk Fusion 360 AddIns folders before installing.',
      mbError, MB_OK);
    Result := False;
  end;
  if not Result then Exit;
  Result := RequireFusionClosed('installing');
end;

function InitializeUninstall(): Boolean;
var
  ResultCode: Integer;
  ScriptPath, Params: String;
begin
  Result := True;
  DeleteProfilesAfterUninstall := False;
  LcdRemovalSucceeded := False;
  RegQueryStringValue(HKCU, 'Software\OpenSPMouse Personal', 'FusionAddInDir', AddInDirForUninstall);
  if not RequireFusionClosed('uninstalling') then
  begin
    Result := False;
    Exit;
  end;
  if UninstallSilent then Exit;
  if MsgBox('Remove the SpacePilot Pro LCD WinUSB package before uninstalling OpenSPMouse Personal? The helper verifies the exact MI_00 device and may request administrator approval. Choose No to keep the current binding.',
      mbConfirmation, MB_YESNO) = IDYES then
  begin
    ScriptPath := ExpandConstant('{app}\lcd-setup\SpacePilotPro-LcdSetup.ps1');
    Params := '-NoProfile -ExecutionPolicy Bypass -File "' + ScriptPath + '" -Action Remove -ConfirmedByUninstaller';
    if not Exec(ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe'),
        Params, '', SW_SHOWNORMAL, ewWaitUntilTerminated, ResultCode) or
        (ResultCode <> 0) then
    begin
      if MsgBox('The LCD driver cleanup did not complete. Continue uninstalling the app? You can restore MI_00 later through Device Manager using LCD-setup.txt.',
          mbConfirmation, MB_YESNO) = IDNO then Result := False;
    end
    else
      LcdRemovalSucceeded := True;
  end;
  if Result then
    DeleteProfilesAfterUninstall := MsgBox('Keep your OpenSPMouse profiles and settings for a later reinstall? Choose No to delete profiles.json.',
      mbConfirmation, MB_YESNO) = IDNO;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if (CurUninstallStep = usPostUninstall) and DeleteProfilesAfterUninstall then
  begin
    DeleteFile(ExpandConstant('{userappdata}\OpenSPMouse\profiles.json'));
    RemoveDir(ExpandConstant('{userappdata}\OpenSPMouse'));
  end;
end;
