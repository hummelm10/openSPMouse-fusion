[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidatePattern('^[0-9]+\.[0-9]+\.[0-9]+([-.][A-Za-z0-9.]+)?$')]
    [string]$Version,
    [ValidatePattern('^[0-9]+\.[0-9]+\.[0-9]+([-.][A-Za-z0-9.]+)?$')]
    [string]$CoreVersion,
    [string]$IsccPath
)

$ErrorActionPreference = 'Stop'
if (-not $CoreVersion) { $CoreVersion = $Version }
$fusionRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$repoName = 'hummelm10/openSPMouse-fusion'
$artifactsRoot = Join-Path $fusionRoot 'artifacts'
$installerScript = Join-Path $fusionRoot 'packaging\OpenSPMouse-Fusion.iss'
$archive = Join-Path $artifactsRoot "OpenSPMouseFusion-$Version-win-x64.zip"
$installer = Join-Path $artifactsRoot "installer\OpenSPMouseFusion-$Version-win-x64.exe"
$sidecarPath = Join-Path $artifactsRoot "installer\OpenSPMouseFusion-$Version-manifest.json"
foreach ($existing in @($archive, $installer, $sidecarPath)) {
    if (Test-Path -LiteralPath $existing) {
        throw "Refusing to replace an existing versioned Fusion artifact: $existing"
    }
}

function Assert-ExpectedPushedFusion {
    $remoteUrl = (& git -C $fusionRoot remote get-url origin)
    if ($LASTEXITCODE -ne 0 -or $remoteUrl.Trim() -notmatch
        '^(?:https://(?:[^/@]+@)?github\.com/|ssh://git@github\.com(?::22)?/|git@github\.com:)hummelm10/openSPMouse-fusion(?:\.git)?/?$') {
        throw 'Refusing to package: this is not the expected Fusion checkout.'
    }
    $visibility = (& gh repo view $repoName --json visibility --jq '.visibility')
    $visibilityValue = ([string]($visibility -join '')).Trim().ToUpperInvariant()
    if ($LASTEXITCODE -ne 0 -or $visibilityValue -notin @('PRIVATE', 'PUBLIC')) {
        throw "Refusing to package: $repoName visibility is not confirmed PUBLIC or PRIVATE."
    }
    if (& git -C $fusionRoot status --porcelain) {
        throw 'Refusing to package: the Fusion checkout has uncommitted changes.'
    }
    $head = (& git -C $fusionRoot rev-parse HEAD).Trim()
    $remoteHead = ((& git -C $fusionRoot ls-remote --heads origin refs/heads/main) -split '\s+')[0]
    if ($LASTEXITCODE -ne 0 -or $head -notmatch '^[0-9a-f]{40}$' -or $remoteHead -ne $head) {
        throw 'Refusing to package: Fusion HEAD has not been pushed to origin/main.'
    }
    return $head
}

function ConvertFrom-AddInManifest([string]$jsonText) {
    if ($PSVersionTable.PSVersion.Major -ge 6) {
        return ConvertFrom-Json -InputObject $jsonText -AsHashtable
    }
    Add-Type -AssemblyName System.Web.Extensions
    $serializer = New-Object System.Web.Script.Serialization.JavaScriptSerializer
    return $serializer.DeserializeObject($jsonText)
}

if (-not (Get-Command git -ErrorAction SilentlyContinue) -or
    -not (Get-Command gh -ErrorAction SilentlyContinue)) {
    throw 'Git and GitHub CLI are required for release checks.'
}
$fusionCommit = Assert-ExpectedPushedFusion

if (-not $IsccPath) {
    $compiler = Get-Command ISCC.exe -ErrorAction SilentlyContinue
    if ($compiler) { $IsccPath = $compiler.Source }
    else {
        foreach ($candidate in @(
            "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe",
            "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
            "$env:ProgramFiles\Inno Setup 6\ISCC.exe",
            "$env:LOCALAPPDATA\Programs\Inno Setup 7\ISCC.exe"
        )) {
            if (Test-Path -LiteralPath $candidate -PathType Leaf) {
                $IsccPath = $candidate
                break
            }
        }
    }
}
if (-not $IsccPath -or -not (Test-Path -LiteralPath $IsccPath -PathType Leaf)) {
    throw 'Inno Setup 6.3 or newer is required; pass -IsccPath if it is installed elsewhere.'
}

$stageDir = Join-Path $artifactsRoot ("fusion-stage-$Version-" + [Guid]::NewGuid().ToString('N'))
$addinStage = Join-Path $stageDir 'OpenSPMouseFusion'
New-Item -ItemType Directory -Path $addinStage -Force | Out-Null
$tracked = @(& git -C $fusionRoot ls-files -- OpenSPMouseFusion)
if ($LASTEXITCODE -ne 0 -or $tracked.Count -eq 0) { throw 'No tracked Fusion add-in files were found.' }
foreach ($relative in $tracked) {
    if ($relative -notmatch '^OpenSPMouseFusion/[A-Za-z0-9_.-]+$' -or
        $relative -match '(?i)(?:__pycache__|\.pyc$|\.xml$|vendor)') {
        throw "Unexpected add-in source path: $relative"
    }
    Copy-Item -LiteralPath (Join-Path $fusionRoot $relative) -Destination $addinStage
}
foreach ($required in @('OpenSPMouseFusion.py', 'OpenSPMouseFusion.manifest', 'camera_math.py')) {
    if (-not (Test-Path -LiteralPath (Join-Path $addinStage $required) -PathType Leaf)) {
        throw "Missing Fusion add-in source: $required"
    }
}
$addinManifestPath = Join-Path $addinStage 'OpenSPMouseFusion.manifest'
$addinManifest = ConvertFrom-AddInManifest (Get-Content -LiteralPath $addinManifestPath -Raw)
if ($addinManifest['type'] -ne 'addin' -or $addinManifest['runOnStartup'] -ne $true) {
    throw 'The Fusion add-in manifest is not the expected startup add-in.'
}
$addinManifest['version'] = $Version
[System.IO.File]::WriteAllText($addinManifestPath,
    (ConvertTo-Json -InputObject $addinManifest -Depth 20), [System.Text.UTF8Encoding]::new($false))
Copy-Item -LiteralPath (Join-Path $fusionRoot 'LICENSE') -Destination (Join-Path $stageDir 'LICENSE-FUSION.txt')
Copy-Item -LiteralPath (Join-Path $fusionRoot 'FUSION-EXCEPTION.md') -Destination $stageDir
Copy-Item -LiteralPath (Join-Path $fusionRoot 'packaging\Fusion-setup.txt') -Destination $stageDir

$manifest = [ordered]@{
    version = $Version
    repository = $repoName
    fusionCommit = $fusionCommit
    kind = 'fusion-addin-only'
    matchingCoreVersion = $CoreVersion
}
$manifestPath = Join-Path $stageDir 'build-manifest.json'
$manifest | ConvertTo-Json | Set-Content -LiteralPath $manifestPath -Encoding utf8
Compress-Archive -Path (Join-Path $stageDir '*') -DestinationPath $archive -Force

$fusionCommitAfterStage = Assert-ExpectedPushedFusion
if ($fusionCommitAfterStage -ne $fusionCommit) { throw 'Fusion source changed during packaging.' }
& $IsccPath /Qp "/DAppVersion=$Version" "/DStageDir=$stageDir" $installerScript
if ($LASTEXITCODE -ne 0) { throw "Inno Setup failed with exit code $LASTEXITCODE." }

if (-not (Test-Path -LiteralPath $installer -PathType Leaf)) {
    throw "Expected Fusion add-in installer missing: $installer"
}
$sidecar = [ordered]@{
    version = $Version
    repository = $repoName
    fusionCommit = $fusionCommit
    kind = 'fusion-addin-only'
    matchingCoreVersion = $CoreVersion
    archiveSha256 = (Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash
    installerSha256 = (Get-FileHash -LiteralPath $installer -Algorithm SHA256).Hash
}
$sidecar | ConvertTo-Json | Set-Content -LiteralPath $sidecarPath -Encoding utf8
Write-Host "Fusion add-in installer: $installer"
Write-Host "Fusion add-in archive: $archive"
Write-Host "Fusion add-in sidecar: $sidecarPath"
