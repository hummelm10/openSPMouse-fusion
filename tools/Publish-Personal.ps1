param(
    [Parameter(Mandatory = $true)]
    [ValidatePattern('^[0-9]+\.[0-9]+\.[0-9]+([-.][A-Za-z0-9.]+)?$')]
    [string] $Version,
    [switch] $Publish
)

$ErrorActionPreference = 'Stop'
$fusionRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$coreRoot = (Resolve-Path (Join-Path $fusionRoot '..')).Path
$repoName = 'hummelm10/openSPMouse-fusion'
$tag = "personal-v$Version"

function Assert-CommandSuccess([string] $description) {
    if ($LASTEXITCODE -ne 0) { throw "$description failed (exit $LASTEXITCODE)." }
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
$stage = Join-Path $artifactsRoot "stage-$Version-$stamp"
$appOutput = Join-Path $stage 'OpenSPMouse'
New-Item -ItemType Directory -Path $appOutput -Force | Out-Null

$project = Join-Path $coreRoot 'src/OpenSPMouse.App/OpenSPMouse.App.csproj'
& dotnet publish $project -c Release -r win-x64 --self-contained true -p:PublishSingleFile=false -o $appOutput
Assert-CommandSuccess 'OpenSPMouse publish'

$addinOutput = Join-Path $stage 'FusionAddIn'
New-Item -ItemType Directory -Path $addinOutput -Force | Out-Null
Copy-Item -LiteralPath $addinSource -Destination $addinOutput -Recurse
Copy-Item -LiteralPath (Join-Path $coreRoot 'docs/setup.md') -Destination (Join-Path $stage 'SETUP.md')
Copy-Item -LiteralPath (Join-Path $fusionRoot 'RELEASE.md') -Destination (Join-Path $stage 'FUSION-SETUP.md')

$buildInfo = [ordered]@{
    version = $Version
    coreRepository = 'hummelm10/openSPMouse'
    coreCommit = $coreCommit
    fusionRepository = $repoName
    fusionCommit = $fusionCommit
    builtUtc = (Get-Date).ToUniversalTime().ToString('o')
}
$buildInfo | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $stage 'build-manifest.json') -Encoding utf8

$archive = Join-Path $artifactsRoot "OpenSPMouse-$Version-personal-win-x64.zip"
Compress-Archive -Path (Join-Path $stage '*') -DestinationPath $archive -CompressionLevel Optimal -Force
Write-Output "Built private personal bundle: $archive"

if ($Publish) {
    $notes = Join-Path $artifactsRoot "release-notes-$Version.txt"
    @(
        "OpenSPMouse personal release $Version",
        '',
        "Core commit: $coreCommit",
        "Fusion adapter commit: $fusionCommit",
        '',
        'Private personal build containing the Autodesk Fusion add-in.'
    ) | Set-Content -LiteralPath $notes -Encoding utf8
    $visibilityAgain = (& gh repo view $repoName --json visibility --jq '.visibility')
    Assert-CommandSuccess 'Final GitHub visibility check'
    if ($visibilityAgain.Trim() -ne 'PRIVATE') { throw 'Release target is no longer private.' }
    & gh release create $tag $archive --repo $repoName --title "OpenSPMouse $Version (personal)" --notes-file $notes --prerelease --target main
    Assert-CommandSuccess 'Private release publication'
}
