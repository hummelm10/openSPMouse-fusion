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
Source: "Personal-setup.txt"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\OpenSPMouse Personal"; Filename: "{app}\OpenSPMouse.App.exe"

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
