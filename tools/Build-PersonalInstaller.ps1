[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidatePattern('^[0-9]+\.[0-9]+\.[0-9]+([-.][A-Za-z0-9.]+)?$')]
    [string]$Version,
    [string]$IsccPath
)

$ErrorActionPreference = 'Stop'
$fusionRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$artifactsRoot = Join-Path $fusionRoot 'artifacts'
$archive = Join-Path $artifactsRoot "OpenSPMouse-$Version-personal-win-x64.zip"
$installerOutput = Join-Path $artifactsRoot "installer\OpenSPMouse-$Version-personal-win-x64.exe"
$manifestOutput = Join-Path $artifactsRoot "installer\OpenSPMouse-$Version-personal-manifest.json"
$installerScript = Join-Path $fusionRoot 'packaging\OpenSPMouse-Personal.iss'
$repoName = 'hummelm10/openSPMouse-fusion'

function Assert-FusionOrigin {
    $remoteUrl = (& git -C $fusionRoot remote get-url origin)
    if ($LASTEXITCODE -ne 0 -or -not $remoteUrl) {
        throw 'Cannot verify the private Fusion checkout origin.'
    }
    $expectedOrigin = '^(?:https://(?:[^/@]+@)?github\.com/|ssh://git@github\.com(?::22)?/|git@github\.com:)hummelm10/openSPMouse-fusion(?:\.git)?/?$'
    if ($remoteUrl.Trim() -notmatch $expectedOrigin) {
        throw 'Refusing to package: the Fusion checkout origin is not hummelm10/openSPMouse-fusion on GitHub.'
    }
}

function Assert-PrivateRepository {
    $visibility = (& gh repo view $repoName --json visibility --jq '.visibility')
    if ($LASTEXITCODE -ne 0 -or $visibility.Trim() -ne 'PRIVATE') {
        throw "Refusing to package the private Fusion add-in: $repoName is not confirmed private."
    }
}

if (-not (Get-Command gh -ErrorAction SilentlyContinue) -or
    -not (Get-Command git -ErrorAction SilentlyContinue)) {
    throw 'Git and GitHub CLI (gh) are required to verify the private repository.'
}
Assert-FusionOrigin
Assert-PrivateRepository
foreach ($existingArtifact in @($archive, $installerOutput, $manifestOutput)) {
    if (Test-Path -LiteralPath $existingArtifact -PathType Leaf) {
        throw "Refusing to overwrite an existing personal release artifact: $existingArtifact"
    }
}

# Publish-Personal enforces clean, pushed commits in both repositories, checks
# the core/private boundary, and creates the manifest-bearing archive.
& (Join-Path $PSScriptRoot 'Publish-Personal.ps1') -Version $Version
if (-not (Test-Path -LiteralPath $archive -PathType Leaf)) {
    throw "The personal archive was not built: $archive"
}

$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$bundleDir = Join-Path $artifactsRoot "installer-stage-$Version-$stamp-$([Guid]::NewGuid().ToString('N').Substring(0, 8))"
New-Item -ItemType Directory -Path $bundleDir -Force | Out-Null
Expand-Archive -LiteralPath $archive -DestinationPath $bundleDir

foreach ($relative in @(
    'OpenSPMouse\OpenSPMouse.App.exe',
    'FusionAddIn\OpenSPMouseFusion\OpenSPMouseFusion.py',
    'FusionAddIn\OpenSPMouseFusion\OpenSPMouseFusion.manifest',
    'assets\branding\openspmouse-logo-light.svg',
    'assets\branding\openspmouse-logo-dark.svg',
    'build-manifest.json',
    'LICENSE-CORE.txt',
    'LICENSE-FUSION.txt',
    'FUSION-EXCEPTION.md',
    'LCD-setup.txt',
    'lcd-setup\SpacePilotPro-LcdSetup.ps1',
    'lcd-setup\zadig-2.9.exe',
    'lcd-setup\libwdi-v1.5.1-source.zip',
    'lcd-setup\Zadig-NOTICE.txt'
)) {
    if (-not (Test-Path -LiteralPath (Join-Path $bundleDir $relative) -PathType Leaf)) {
        throw "The personal archive is incomplete: $relative"
    }
}

$manifest = Get-Content -LiteralPath (Join-Path $bundleDir 'build-manifest.json') -Raw | ConvertFrom-Json
if ($manifest.version -ne $Version -or -not $manifest.coreCommit -or -not $manifest.fusionCommit) {
    throw 'The personal archive build manifest is incomplete or has a different version.'
}

$zadig = Join-Path $bundleDir 'lcd-setup\zadig-2.9.exe'
if ((Get-FileHash -LiteralPath $zadig -Algorithm SHA256).Hash -ne
    '4ECAA95DF3DA3621486A043AEF8B3050B8BAFE7C901402871E816229EF82039B') {
    throw 'The bundled Zadig executable hash does not match the verified official release.'
}
$zadigSignature = Get-AuthenticodeSignature -LiteralPath $zadig
if ($zadigSignature.Status -ne 'Valid' -or
    $zadigSignature.SignerCertificate.Subject -notmatch '(^|,\s*)CN=Akeo Consulting(,|$)') {
    throw 'The bundled Zadig executable is not validly signed by Akeo Consulting.'
}

if (-not $IsccPath) {
    $compiler = Get-Command ISCC.exe -ErrorAction SilentlyContinue
    if ($compiler) {
        $IsccPath = $compiler.Source
    } else {
        foreach ($candidate in @(
            "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe",
            "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
            "$env:ProgramFiles\Inno Setup 6\ISCC.exe",
            "$env:LOCALAPPDATA\Programs\Inno Setup 7\ISCC.exe",
            "${env:ProgramFiles(x86)}\Inno Setup 7\ISCC.exe",
            "$env:ProgramFiles\Inno Setup 7\ISCC.exe"
        )) {
            if (Test-Path -LiteralPath $candidate -PathType Leaf) {
                $IsccPath = $candidate
                break
            }
        }
    }
}
if (-not $IsccPath -or -not (Test-Path -LiteralPath $IsccPath -PathType Leaf)) {
    throw 'Inno Setup 6.3 or newer is required. Install it from https://jrsoftware.org/isdl.php or pass -IsccPath.'
}

Assert-PrivateRepository
Assert-FusionOrigin
& $IsccPath /Qp "/DAppVersion=$Version" "/DBundleDir=$bundleDir" $installerScript
if ($LASTEXITCODE -ne 0) {
    throw "Inno Setup failed with exit code $LASTEXITCODE."
}

$installer = $installerOutput
if (-not (Test-Path -LiteralPath $installer -PathType Leaf)) {
    throw "Inno Setup completed but the expected installer was not found: $installer"
}
Assert-PrivateRepository
Assert-FusionOrigin

# Compilation can take long enough for a source checkout or remote branch to
# change. Never label an installer with commits other than the archive's.
foreach ($revision in @(
    @{ Path = (Resolve-Path (Join-Path $fusionRoot '..')).Path; Expected = $manifest.coreCommit },
    @{ Path = $fusionRoot; Expected = $manifest.fusionCommit }
)) {
    $pending = (& git -C $revision.Path status --porcelain)
    if ($LASTEXITCODE -ne 0 -or $pending) {
        throw "Source checkout changed during installer compilation: $($revision.Path)"
    }
    $localHead = (& git -C $revision.Path rev-parse HEAD)
    if ($LASTEXITCODE -ne 0 -or $localHead.Trim() -ne $revision.Expected) {
        throw "Local source revision no longer matches the archive: $($revision.Path)"
    }
    $remoteLine = (& git -C $revision.Path ls-remote --heads origin refs/heads/main)
    if ($LASTEXITCODE -ne 0 -or -not $remoteLine -or
        -not (($remoteLine -join "`n") -match '^([0-9a-fA-F]{40})\s+refs/heads/main$') -or
        $Matches[1] -ne $revision.Expected) {
        throw "Pushed origin/main no longer matches the archive: $($revision.Path)"
    }
}

$releaseManifest = [ordered]@{
    version = $Version
    coreRepository = 'hummelm10/openSPMouse'
    coreCommit = $manifest.coreCommit
    fusionRepository = $repoName
    fusionCommit = $manifest.fusionCommit
    archiveSha256 = (Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash
    installerSha256 = (Get-FileHash -LiteralPath $installer -Algorithm SHA256).Hash
    privateFusionIncluded = $true
    lcdDriverIncluded = $false
    guidedLcdToolIncluded = $true
}
$releaseManifestPath = $manifestOutput
$releaseManifest | ConvertTo-Json | Set-Content -LiteralPath $releaseManifestPath -Encoding utf8
Write-Host "Built private personal installer: $installer"
Write-Host "Installer manifest: $releaseManifestPath"
