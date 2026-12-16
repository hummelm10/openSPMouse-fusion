[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidatePattern('^[0-9]+\.[0-9]+\.[0-9]+([-.][A-Za-z0-9.]+)?$')]
    [string] $Version
)

$ErrorActionPreference = 'Stop'
$fusionRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$coreRoot = (Resolve-Path (Join-Path $fusionRoot '..')).Path
$repoName = 'hummelm10/openSPMouse-fusion'

function Assert-CommandSuccess([string] $description) {
    if ($LASTEXITCODE -ne 0) { throw "$description failed (exit $LASTEXITCODE)." }
}

function ConvertFrom-AddInManifest([string]$jsonText) {
    if ($PSVersionTable.PSVersion.Major -ge 6) {
        return ConvertFrom-Json -InputObject $jsonText -AsHashtable
    }
    Add-Type -AssemblyName System.Web.Extensions
    $serializer = New-Object System.Web.Script.Serialization.JavaScriptSerializer
    return $serializer.DeserializeObject($jsonText)
}

$visibility = (& gh repo view $repoName --json visibility --jq '.visibility')
Assert-CommandSuccess 'GitHub visibility check'
if ($visibility.Trim() -ne 'PRIVATE') {
    throw "Refusing to package or publish: $repoName is not private."
}

$trackedFusion = (& git -C $coreRoot ls-files 'fusion-private')
Assert-CommandSuccess 'Core repository boundary check'
if ($trackedFusion) {
    throw 'Fusion files are tracked by the core repository; fix the repository boundary first.'
}

foreach ($repoPath in @($coreRoot, $fusionRoot)) {
    $pending = (& git -C $repoPath status --porcelain)
    Assert-CommandSuccess "Git status at $repoPath"
    if ($pending) { throw "Commit changes in $repoPath before building a personal release." }
    $localCommit = (& git -C $repoPath rev-parse HEAD).Trim()
    Assert-CommandSuccess "Local revision at $repoPath"
    $remoteCommit = (& git -C $repoPath rev-parse origin/main).Trim()
    Assert-CommandSuccess "Pushed revision at $repoPath"
    if ($localCommit -ne $remoteCommit) {
        throw "Push $repoPath before building a personal release."
    }
}

$addinSource = Join-Path $fusionRoot 'OpenSPMouseFusion'
if (-not (Test-Path (Join-Path $addinSource 'OpenSPMouseFusion.py'))) {
    throw 'Fusion add-in source is missing from the private repository.'
}

$coreCommit = (& git -C $coreRoot rev-parse HEAD).Trim()
Assert-CommandSuccess 'Core revision lookup'
$fusionCommit = (& git -C $fusionRoot rev-parse HEAD).Trim()
Assert-CommandSuccess 'Fusion revision lookup'

$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$artifactsRoot = Join-Path $fusionRoot 'artifacts'
$archive = Join-Path $artifactsRoot "OpenSPMouse-$Version-personal-win-x64.zip"
if (Test-Path -LiteralPath $archive -PathType Leaf) {
    throw "A personal archive for $Version already exists. Choose a new version rather than overwrite a tested artifact."
}
$stage = Join-Path $artifactsRoot "stage-$Version-$stamp"
$appOutput = Join-Path $stage 'OpenSPMouse'
New-Item -ItemType Directory -Path $appOutput -Force | Out-Null

$project = Join-Path $coreRoot 'src/OpenSPMouse.App/OpenSPMouse.App.csproj'
& dotnet publish $project -c Release -r win-x64 --self-contained true -p:PublishSingleFile=false `
    "-p:Version=$Version" '-p:OpenSPMouseUpdateChannel=stable' -o $appOutput
Assert-CommandSuccess 'OpenSPMouse publish'

$lcdSetupOutput = Join-Path $stage 'lcd-setup'
& (Join-Path $coreRoot 'packaging/Prepare-Zadig.ps1') -DestinationDirectory $lcdSetupOutput
Copy-Item -LiteralPath (Join-Path $coreRoot 'packaging/SpacePilotPro-LcdSetup.ps1') `
    -Destination (Join-Path $lcdSetupOutput 'SpacePilotPro-LcdSetup.ps1')

$addinOutput = Join-Path $stage 'FusionAddIn'
New-Item -ItemType Directory -Path $addinOutput -Force | Out-Null
$trackedAddinFiles = @(& git -C $fusionRoot ls-files -- 'OpenSPMouseFusion')
Assert-CommandSuccess 'Fusion source file listing'
foreach ($sourceFile in $trackedAddinFiles) {
    $relativePath = $sourceFile.Substring('OpenSPMouseFusion/'.Length)
    $destination = Join-Path $addinOutput (Join-Path 'OpenSPMouseFusion' $relativePath)
    New-Item -ItemType Directory -Path (Split-Path $destination -Parent) -Force | Out-Null
    Copy-Item -LiteralPath (Join-Path $fusionRoot $sourceFile) -Destination $destination
}
$addinManifestPath = Join-Path $addinOutput 'OpenSPMouseFusion\OpenSPMouseFusion.manifest'
$addinManifest = ConvertFrom-AddInManifest (Get-Content -LiteralPath $addinManifestPath -Raw)
if ($addinManifest['type'] -ne 'addin' -or $addinManifest['runOnStartup'] -ne $true) {
    throw 'The Fusion add-in manifest is not the expected startup add-in.'
}
$addinManifest['version'] = $Version
[System.IO.File]::WriteAllText($addinManifestPath,
    (ConvertTo-Json -InputObject $addinManifest -Depth 20),
    [System.Text.UTF8Encoding]::new($false))
Copy-Item -LiteralPath (Join-Path $coreRoot 'docs/setup.md') -Destination (Join-Path $stage 'SETUP.md')
Copy-Item -LiteralPath (Join-Path $coreRoot 'docs/winusb-setup.md') -Destination (Join-Path $stage 'WINUSB-SETUP.md')
Copy-Item -LiteralPath (Join-Path $coreRoot 'packaging/LCD-setup.txt') -Destination (Join-Path $stage 'LCD-setup.txt')
Copy-Item -LiteralPath (Join-Path $coreRoot 'README.md') -Destination (Join-Path $stage 'README.md')
$brandingOutput = Join-Path $stage 'assets/branding'
New-Item -ItemType Directory -Path $brandingOutput -Force | Out-Null
foreach ($asset in @(
    'openspmouse-mark.png', 'openspmouse-logo.png', 'openspmouse.ico',
    'openspmouse-logo-light.svg', 'openspmouse-logo-dark.svg',
    'README.md', 'build_icon.py'
)) {
    Copy-Item -LiteralPath (Join-Path $coreRoot "assets/branding/$asset") -Destination (Join-Path $brandingOutput $asset)
}
$docsOutput = Join-Path $stage 'docs'
New-Item -ItemType Directory -Path $docsOutput -Force | Out-Null
foreach ($document in @('architecture.md', 'hardware-protocol.md', 'setup.md', 'winusb-setup.md')) {
    Copy-Item -LiteralPath (Join-Path $coreRoot "docs/$document") -Destination (Join-Path $docsOutput $document)
}
Copy-Item -LiteralPath (Join-Path $fusionRoot 'RELEASE.md') -Destination (Join-Path $stage 'FUSION-SETUP.md')
Copy-Item -LiteralPath (Join-Path $coreRoot 'LICENSE') -Destination (Join-Path $stage 'LICENSE-CORE.txt')
Copy-Item -LiteralPath (Join-Path $fusionRoot 'LICENSE') -Destination (Join-Path $stage 'LICENSE-FUSION.txt')
Copy-Item -LiteralPath (Join-Path $fusionRoot 'FUSION-EXCEPTION.md') -Destination (Join-Path $stage 'FUSION-EXCEPTION.md')

$buildInfo = [ordered]@{
    version = $Version
    coreRepository = 'hummelm10/openSPMouse'
    coreCommit = $coreCommit
    fusionRepository = $repoName
    fusionCommit = $fusionCommit
    builtUtc = (Get-Date).ToUniversalTime().ToString('o')
}
$buildInfo | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $stage 'build-manifest.json') -Encoding utf8

Compress-Archive -Path (Join-Path $stage '*') -DestinationPath $archive -CompressionLevel Optimal
Write-Output "Built private personal bundle: $archive"
