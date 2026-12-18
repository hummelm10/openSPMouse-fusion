[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidatePattern('^[0-9]+\.[0-9]+\.[0-9]+([-.][A-Za-z0-9.]+)?$')]
    [string]$Version,
    [Parameter(Mandatory = $true)]
    [ValidatePattern('^[0-9a-fA-F]{64}$')]
    [string]$ExpectedInstallerSha256,
    [Parameter(Mandatory = $true)]
    [ValidatePattern('^[0-9a-fA-F]{64}$')]
    [string]$ExpectedArchiveSha256,
    [ValidateSet('Pending', 'Verified')]
    [string]$InstallVerificationStatus,
    [switch]$Publish
)

$ErrorActionPreference = 'Stop'
$fusionRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$repoName = 'hummelm10/openSPMouse-fusion'
$tag = "fusion-v$Version"
$artifactsRoot = Join-Path $fusionRoot 'artifacts'
$installer = Join-Path $artifactsRoot "installer\OpenSPMouseFusion-$Version-win-x64.exe"
$archive = Join-Path $artifactsRoot "OpenSPMouseFusion-$Version-win-x64.zip"
$sidecarPath = Join-Path $artifactsRoot "installer\OpenSPMouseFusion-$Version-manifest.json"

function Assert-ExpectedOrigin {
    $remoteUrl = (& git -C $fusionRoot remote get-url origin)
    if ($LASTEXITCODE -ne 0 -or $remoteUrl.Trim() -notmatch
        '^(?:https://(?:[^/@]+@)?github\.com/|ssh://git@github\.com(?::22)?/|git@github\.com:)hummelm10/openSPMouse-fusion(?:\.git)?/?$') {
        throw 'Refusing to release: unexpected Fusion Git origin.'
    }
    $visibility = (& gh repo view $repoName --json visibility --jq '.visibility')
    $visibilityValue = ([string]($visibility -join '')).Trim().ToUpperInvariant()
    if ($LASTEXITCODE -ne 0 -or $visibilityValue -notin @('PRIVATE', 'PUBLIC')) {
        throw "Refusing to release: $repoName visibility is not confirmed PUBLIC or PRIVATE."
    }
}

function Get-CleanPushedHead {
    if (& git -C $fusionRoot status --porcelain) {
        throw 'Refusing to release: the Fusion checkout has uncommitted changes.'
    }
    $head = (& git -C $fusionRoot rev-parse HEAD).Trim()
    $remoteLine = & git -C $fusionRoot ls-remote --heads origin refs/heads/main
    if ($LASTEXITCODE -ne 0 -or $head -notmatch '^[0-9a-fA-F]{40}$' -or
        (($remoteLine -split '\s+')[0] -ne $head)) {
        throw 'Refusing to release: Fusion HEAD is not pushed to origin/main.'
    }
    return $head
}

function Assert-RemoteTag([string]$head) {
    $lines = @(& git -C $fusionRoot ls-remote --tags origin "refs/tags/$tag" "refs/tags/$tag^{}")
    if ($LASTEXITCODE -ne 0 -or $lines.Count -eq 0) { throw "Remote tag $tag is missing." }
    $peeled = @($lines | Where-Object { $_ -match "\srefs/tags/$([regex]::Escape($tag))\^\{\}$" })
    $direct = @($lines | Where-Object { $_ -match "\srefs/tags/$([regex]::Escape($tag))$" })
    $chosen = if ($peeled.Count -eq 1) { $peeled[0] } elseif ($direct.Count -eq 1) { $direct[0] } else { $null }
    if (-not $chosen -or ($chosen -split '\s+')[0] -ne $head) {
        throw "Remote tag $tag does not point to the packaged Fusion commit."
    }
}

function Assert-Hash([string]$path, [string]$expected) {
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { throw "Missing release artifact: $path" }
    $actual = (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash
    if ($actual -ne $expected) { throw "SHA-256 mismatch: $path" }
}

function ConvertFrom-AddInManifest([string]$jsonText) {
    if ($PSVersionTable.PSVersion.Major -ge 6) {
        return ConvertFrom-Json -InputObject $jsonText -AsHashtable
    }
    Add-Type -AssemblyName System.Web.Extensions
    $serializer = New-Object System.Web.Script.Serialization.JavaScriptSerializer
    return $serializer.DeserializeObject($jsonText)
}

function Get-Release {
    # GitHub's release-by-tag API returns 404 while a release is still draft.
    $json = & gh api "repos/$repoName/releases?per_page=100"
    if ($LASTEXITCODE -ne 0 -or -not $json) { throw "Cannot inspect release $tag." }
    $matches = @((($json -join "`n") | ConvertFrom-Json) |
        Where-Object tag_name -eq $tag)
    if ($matches.Count -ne 1) { throw "Cannot find a unique release for $tag." }
    return $matches[0]
}

function Assert-Assets($release, $paths) {
    if ($release.tag_name -ne $tag -or @($release.assets).Count -ne $paths.Count) {
        throw 'Release tag or asset count does not match.'
    }
    foreach ($path in $paths) {
        $name = Split-Path $path -Leaf
        $hash = (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant()
        $asset = @($release.assets | Where-Object name -eq $name)
        if ($asset.Count -ne 1 -or $asset[0].state -ne 'uploaded' -or
            $asset[0].size -ne (Get-Item -LiteralPath $path).Length -or
            $asset[0].digest -ne "sha256:$hash") {
            throw "Uploaded asset failed digest/size verification: $name"
        }
    }
}

if (-not (Get-Command git -ErrorAction SilentlyContinue) -or
    -not (Get-Command gh -ErrorAction SilentlyContinue)) {
    throw 'Git and GitHub CLI are required.'
}
Assert-ExpectedOrigin
$head = Get-CleanPushedHead
$sidecar = Get-Content -LiteralPath $sidecarPath -Raw | ConvertFrom-Json
$matchingCoreVersion = [string]$sidecar.matchingCoreVersion
if ($sidecar.version -ne $Version -or $sidecar.repository -ne $repoName -or
    $sidecar.fusionCommit -ne $head -or $sidecar.kind -ne 'fusion-addin-only' -or
    $matchingCoreVersion -notmatch '^[0-9]+\.[0-9]+\.[0-9]+([-.][A-Za-z0-9.]+)?$' -or
    $sidecar.installerSha256 -ne $ExpectedInstallerSha256 -or
    $sidecar.archiveSha256 -ne $ExpectedArchiveSha256) {
    throw 'Fusion release sidecar does not match this version, commit, and expected hashes.'
}
Assert-Hash $installer $ExpectedInstallerSha256
Assert-Hash $archive $ExpectedArchiveSha256

Add-Type -AssemblyName System.IO.Compression.ZipFile
$zip = [System.IO.Compression.ZipFile]::OpenRead($archive)
try {
    $names = @($zip.Entries | ForEach-Object FullName)
    foreach ($required in @(
        'OpenSPMouseFusion/OpenSPMouseFusion.py',
        'OpenSPMouseFusion/OpenSPMouseFusion.manifest',
        'OpenSPMouseFusion/camera_math.py',
        'build-manifest.json', 'LICENSE-FUSION.txt', 'FUSION-EXCEPTION.md',
        'Fusion-setup.txt')) {
        if ($names -notcontains $required) { throw "Fusion ZIP lacks $required" }
    }
    if ($names | Where-Object { $_ -match '(^|/)(?:\.git|local-data|vendor-assets|__pycache__)(/|$)|(?i)\.pyc$|(?i)\.xml$' }) {
        throw 'Fusion ZIP contains a local or vendor file.'
    }
    $entry = @($zip.Entries | Where-Object FullName -eq 'build-manifest.json')
    if ($entry.Count -ne 1) { throw 'Fusion ZIP has no unique build manifest.' }
    $reader = [System.IO.StreamReader]::new($entry[0].Open())
    try { $manifest = $reader.ReadToEnd() | ConvertFrom-Json }
    finally { $reader.Dispose() }
    if ($manifest.version -ne $Version -or $manifest.repository -ne $repoName -or
        $manifest.fusionCommit -ne $head -or $manifest.kind -ne 'fusion-addin-only' -or
        $manifest.matchingCoreVersion -ne $matchingCoreVersion) {
        throw 'Fusion ZIP manifest does not match source and sidecar.'
    }
    $addinEntry = @($zip.Entries | Where-Object FullName -eq 'OpenSPMouseFusion/OpenSPMouseFusion.manifest')
    if ($addinEntry.Count -ne 1) { throw 'Fusion ZIP has no unique add-in manifest.' }
    $addinReader = [System.IO.StreamReader]::new($addinEntry[0].Open())
    try { $addinManifest = ConvertFrom-AddInManifest ($addinReader.ReadToEnd()) }
    finally { $addinReader.Dispose() }
    if ($addinManifest['version'] -ne $Version -or $addinManifest['type'] -ne 'addin' -or
        $addinManifest['runOnStartup'] -ne $true) {
        throw 'Fusion add-in manifest does not match the packaged version and startup behavior.'
    }
}
finally { $zip.Dispose() }
Assert-RemoteTag $head
Write-Host "Validated Fusion add-in artifacts for $tag at $head."
if (-not $Publish) { return }
if (-not $InstallVerificationStatus) {
    throw 'Specify -InstallVerificationStatus Pending or Verified before publishing.'
}

$existing = & gh release view $tag --repo $repoName --json id --jq '.id' 2>&1
if ($LASTEXITCODE -eq 0) { throw "Release $tag already exists; refusing replacement." }
if (($existing -join "`n") -notmatch 'release not found') {
    throw "Cannot establish that release $tag is absent."
}
Assert-ExpectedOrigin
if ((Get-CleanPushedHead) -ne $head) { throw 'Fusion HEAD changed during release validation.' }
Assert-RemoteTag $head
Assert-Hash $installer $ExpectedInstallerSha256
Assert-Hash $archive $ExpectedArchiveSha256

$notesPath = Join-Path $artifactsRoot "installer\fusion-release-notes-$Version.txt"
@(
    "OpenSPMouse Fusion add-in $Version (preview)", '',
    "Fusion commit: $head", "Matching desktop version: $matchingCoreVersion", '',
    'This installer contains only the Fusion add-in. Install the matching OpenSPMouse desktop build separately.',
    "Clean-install and rollback verification: $InstallVerificationStatus."
) | Set-Content -LiteralPath $notesPath -Encoding utf8
& gh release create $tag --repo $repoName --title "OpenSPMouse Fusion $Version" `
    --notes-file $notesPath --draft --prerelease --latest=false --verify-tag
if ($LASTEXITCODE -ne 0) { throw 'Could not create a draft Fusion release.' }
$paths = @($archive, $installer, $sidecarPath)
& gh release upload $tag $paths --repo $repoName
if ($LASTEXITCODE -ne 0) { throw "Asset upload failed; $tag remains a draft." }
$release = Get-Release
if (-not $release.draft -or -not $release.prerelease) { throw 'Draft prerelease state is incorrect.' }
Assert-Assets $release $paths
Assert-ExpectedOrigin
Assert-RemoteTag $head
& gh release edit $tag --repo $repoName --draft=false
if ($LASTEXITCODE -ne 0) { throw "Verified release $tag remains a draft." }
$published = Get-Release
if ($published.draft -or -not $published.prerelease) { throw 'Fusion release publication needs inspection.' }
Assert-Assets $published $paths
Write-Host "Published Fusion prerelease $tag."
