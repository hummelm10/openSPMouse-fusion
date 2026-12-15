[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidatePattern('^[0-9]+\.[0-9]+\.[0-9]+([-.][A-Za-z0-9.]+)?$')]
    [string]$Version,
    [string]$IsccPath,
    [switch]$Publish
)

$ErrorActionPreference = 'Stop'
$fusionRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$artifactsRoot = Join-Path $fusionRoot 'artifacts'
$archive = Join-Path $artifactsRoot "OpenSPMouse-$Version-personal-win-x64.zip"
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
    'build-manifest.json',
    'LICENSE-CORE.txt',
    'LICENSE-FUSION.txt',
    'FUSION-EXCEPTION.md',
    'LCD-setup.txt'
)) {
    if (-not (Test-Path -LiteralPath (Join-Path $bundleDir $relative) -PathType Leaf)) {
        throw "The personal archive is incomplete: $relative"
    }
}

$manifest = Get-Content -LiteralPath (Join-Path $bundleDir 'build-manifest.json') -Raw | ConvertFrom-Json
if ($manifest.version -ne $Version -or -not $manifest.coreCommit -or -not $manifest.fusionCommit) {
    throw 'The personal archive build manifest is incomplete or has a different version.'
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

$installer = Join-Path $artifactsRoot "installer\OpenSPMouse-$Version-personal-win-x64.exe"
if (-not (Test-Path -LiteralPath $installer -PathType Leaf)) {
    throw "Inno Setup completed but the expected installer was not found: $installer"
}
Assert-PrivateRepository
Assert-FusionOrigin

$releaseManifest = [ordered]@{
    version = $Version
    coreCommit = $manifest.coreCommit
    fusionCommit = $manifest.fusionCommit
    installerSha256 = (Get-FileHash -LiteralPath $installer -Algorithm SHA256).Hash
    privateFusionIncluded = $true
    lcdDriverIncluded = $false
}
$releaseManifestPath = Join-Path $artifactsRoot "installer\OpenSPMouse-$Version-personal-manifest.json"
$releaseManifest | ConvertTo-Json | Set-Content -LiteralPath $releaseManifestPath -Encoding utf8
Write-Host "Built private personal installer: $installer"
Write-Host "Installer manifest: $releaseManifestPath"

if ($Publish) {
    $coreRoot = (Resolve-Path (Join-Path $fusionRoot '..')).Path
    foreach ($entry in @(
        @{ Path = $coreRoot; Commit = $manifest.coreCommit },
        @{ Path = $fusionRoot; Commit = $manifest.fusionCommit }
    )) {
        $pending = (& git -C $entry.Path status --porcelain)
        if ($LASTEXITCODE -ne 0 -or $pending) {
            throw "Refusing to publish: checkout is no longer clean at $($entry.Path)."
        }
        $head = (& git -C $entry.Path rev-parse HEAD)
        $remote = (& git -C $entry.Path rev-parse origin/main)
        if ($LASTEXITCODE -ne 0 -or $head.Trim() -ne $entry.Commit -or
            $remote.Trim() -ne $entry.Commit) {
            throw "Refusing to publish: checkout changed after packaging at $($entry.Path)."
        }
    }
    Assert-PrivateRepository
    Assert-FusionOrigin
    $notesPath = Join-Path $artifactsRoot "installer\release-notes-$Version.txt"
    @(
        "OpenSPMouse personal release $Version",
        '',
        "Core commit: $($manifest.coreCommit)",
        "Fusion add-in commit: $($manifest.fusionCommit)",
        '',
        'Private personal build with the desktop app and Autodesk Fusion add-in.',
        'The LCD still requires the guided MI_00 WinUSB setup in LCD-setup.txt.'
    ) | Set-Content -LiteralPath $notesPath -Encoding utf8
    $tag = "personal-v$Version"
    & gh release create $tag $archive $installer $releaseManifestPath --repo $repoName `
        --title "OpenSPMouse $Version (personal)" --notes-file $notesPath `
        --prerelease --target main
    if ($LASTEXITCODE -ne 0) {
        throw "Private release publication failed with exit code $LASTEXITCODE."
    }
    Write-Host "Published private personal release: $tag"
}
