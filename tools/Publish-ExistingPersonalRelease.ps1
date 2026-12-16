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
    [switch]$Publish
)

$ErrorActionPreference = 'Stop'
$fusionRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$coreRoot = (Resolve-Path (Join-Path $fusionRoot '..')).Path
$repoName = 'hummelm10/openSPMouse-fusion'
$coreRepoName = 'hummelm10/openSPMouse'
$tag = "personal-v$Version"
$artifactsRoot = Join-Path $fusionRoot 'artifacts'
$archive = Join-Path $artifactsRoot "OpenSPMouse-$Version-personal-win-x64.zip"
$installer = Join-Path $artifactsRoot "installer\OpenSPMouse-$Version-personal-win-x64.exe"
$sidecarPath = Join-Path $artifactsRoot "installer\OpenSPMouse-$Version-personal-manifest.json"

function Assert-Origin([string]$path, [string]$repository) {
    $remoteUrl = (& git -C $path remote get-url origin)
    if ($LASTEXITCODE -ne 0 -or -not $remoteUrl) {
        throw "Cannot verify Git origin at $path."
    }
    $expected = '^(?:https://(?:[^/@]+@)?github\.com/|ssh://git@github\.com(?::22)?/|git@github\.com:)' +
        [regex]::Escape($repository) + '(?:\.git)?/?$'
    if ($remoteUrl.Trim() -notmatch $expected) {
        throw "Refusing to publish: Git origin at $path is not $repository on GitHub."
    }
}

function Assert-PrivateRepository {
    $visibility = (& gh repo view $repoName --json visibility --jq '.visibility')
    if ($LASTEXITCODE -ne 0 -or -not $visibility -or $visibility.Trim() -ne 'PRIVATE') {
        throw "Refusing to publish: $repoName is not confirmed private."
    }
}

function Get-CleanPushedHead([string]$path) {
    $pending = (& git -C $path status --porcelain)
    if ($LASTEXITCODE -ne 0 -or $pending) {
        throw "Refusing to publish: checkout is not clean at $path."
    }
    $head = (& git -C $path rev-parse HEAD)
    if ($LASTEXITCODE -ne 0 -or $head -notmatch '^[0-9a-fA-F]{40}$') {
        throw "Cannot read Git HEAD at $path."
    }
    $remoteLine = (& git -C $path ls-remote --heads origin refs/heads/main)
    if ($LASTEXITCODE -ne 0 -or -not $remoteLine) {
        throw "Cannot verify the pushed origin/main at $path."
    }
    $remoteText = ($remoteLine -join "`n")
    if (-not ($remoteText -match '^([0-9a-fA-F]{40})\s+refs/heads/main$')) {
        throw "Cannot verify the pushed origin/main at $path."
    }
    $remoteHead = $Matches[1]
    if ($head.Trim() -ne $remoteHead) {
        throw "Refusing to publish: HEAD is not pushed to origin/main at $path."
    }
    return $head.Trim()
}

function Assert-RemoteTag([string]$expectedCommit) {
    $tagLines = @(& git -C $fusionRoot ls-remote --tags origin "refs/tags/$tag" "refs/tags/$tag^{}")
    if ($LASTEXITCODE -ne 0 -or $tagLines.Count -eq 0) {
        throw "The remote tag $tag must exist before publication."
    }
    $peeled = @($tagLines | Where-Object { $_ -match "\srefs/tags/$([regex]::Escape($tag))\^\{\}$" })
    $direct = @($tagLines | Where-Object { $_ -match "\srefs/tags/$([regex]::Escape($tag))$" })
    $chosen = if ($peeled.Count -eq 1) { $peeled[0] } elseif ($direct.Count -eq 1) { $direct[0] } else { $null }
    if (-not $chosen -or -not ($chosen -match '^([0-9a-fA-F]{40})\s+refs/tags/')) {
        throw "Cannot resolve remote tag $tag to a commit."
    }
    $tagCommit = $Matches[1]
    if ($tagCommit -ne $expectedCommit) {
        throw "Remote tag $tag does not point to the Fusion commit in the manifests."
    }
}

function Assert-Hash([string]$path, [string]$expected, [string]$description) {
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
        throw "Missing $description`: $path"
    }
    $actual = (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash
    if ($actual -ne $expected) {
        throw "$description SHA-256 does not match the recorded test hash."
    }
    return $actual
}

function Read-ZipBuildManifest([string]$path) {
    Add-Type -AssemblyName System.IO.Compression.ZipFile
    $zip = [System.IO.Compression.ZipFile]::OpenRead($path)
    try {
        $entries = @($zip.Entries | Where-Object { $_.FullName -eq 'build-manifest.json' })
        if ($entries.Count -ne 1) {
            throw 'The ZIP must contain exactly one root build-manifest.json.'
        }
        $names = @($zip.Entries | ForEach-Object { $_.FullName.Replace('\', '/') })
        $forbidden = @($names | Where-Object {
            $_ -match '(^|/)(?:\.git|local-data|vendor-assets|__pycache__)(/|$)' -or
            $_ -match '(^|/)captures/raw(/|$)' -or $_ -match '(?i)\.xml$' -or
            $_ -match '(?i)(?:worker|hardware-capture).*\.log$'
        })
        if ($forbidden.Count -gt 0) {
            throw "The ZIP contains private captures, vendor assets, or local files: $($forbidden[0])"
        }
        foreach ($required in @(
            'OpenSPMouse/OpenSPMouse.App.exe',
            'FusionAddIn/OpenSPMouseFusion/OpenSPMouseFusion.py',
            'FusionAddIn/OpenSPMouseFusion/OpenSPMouseFusion.manifest',
            'assets/branding/openspmouse-mark.png',
            'assets/branding/openspmouse-logo.png',
            'assets/branding/openspmouse.ico',
            'assets/branding/openspmouse-logo-light.svg',
            'assets/branding/openspmouse-logo-dark.svg',
            'assets/branding/README.md',
            'README.md',
            'LCD-setup.txt',
            'lcd-setup/SpacePilotPro-LcdSetup.ps1',
            'lcd-setup/zadig-2.9.exe',
            'lcd-setup/libwdi-v1.5.1-source.zip',
            'lcd-setup/Zadig-NOTICE.txt'
        )) {
            if ($names -notcontains $required) {
                throw "The ZIP is missing $required."
            }
        }
        $reader = [System.IO.StreamReader]::new($entries[0].Open())
        try {
            return ($reader.ReadToEnd() | ConvertFrom-Json)
        } finally {
            $reader.Dispose()
        }
    } finally {
        $zip.Dispose()
    }
}

function Get-ReleaseFromGitHub {
    # GitHub's release-by-tag API returns 404 while a release is still draft.
    $json = (& gh api "repos/$repoName/releases?per_page=100")
    if ($LASTEXITCODE -ne 0 -or -not $json) {
        throw "Cannot inspect GitHub release $tag."
    }
    $matches = @((($json -join "`n") | ConvertFrom-Json) |
        Where-Object tag_name -eq $tag)
    if ($matches.Count -ne 1) { throw "Cannot find a unique release for $tag." }
    return $matches[0]
}

function Assert-ReleaseAssets($release, $expectedAssets) {
    if ($release.tag_name -ne $tag -or @($release.assets).Count -ne $expectedAssets.Count) {
        throw "Release $tag has an unexpected tag or asset count."
    }
    foreach ($asset in $expectedAssets) {
        $name = Split-Path $asset.Path -Leaf
        $matches = @($release.assets | Where-Object { $_.name -eq $name })
        if ($matches.Count -ne 1 -or $matches[0].state -ne 'uploaded' -or
            $matches[0].size -ne (Get-Item -LiteralPath $asset.Path).Length -or
            $matches[0].digest -ne "sha256:$($asset.Hash.ToLowerInvariant())") {
            throw "Uploaded asset $name has a missing or mismatched size/digest. Release remains a draft."
        }
    }
}

if (-not (Get-Command gh -ErrorAction SilentlyContinue) -or
    -not (Get-Command git -ErrorAction SilentlyContinue)) {
    throw 'Git and GitHub CLI (gh) are required.'
}
Assert-Origin $fusionRoot $repoName
Assert-Origin $coreRoot $coreRepoName
Assert-PrivateRepository
$trackedFusion = (& git -C $coreRoot ls-files -- fusion-private)
if ($LASTEXITCODE -ne 0 -or $trackedFusion) {
    throw 'Refusing to publish: the core repository tracks Fusion files.'
}
$coreHead = Get-CleanPushedHead $coreRoot
$fusionHead = Get-CleanPushedHead $fusionRoot

foreach ($requiredFile in @($archive, $installer, $sidecarPath)) {
    if (-not (Test-Path -LiteralPath $requiredFile -PathType Leaf)) {
        throw "Missing existing release artifact: $requiredFile"
    }
}
$sidecar = Get-Content -LiteralPath $sidecarPath -Raw | ConvertFrom-Json
$zipManifest = Read-ZipBuildManifest $archive
if ($sidecar.version -ne $Version -or $zipManifest.version -ne $Version -or
    $sidecar.coreRepository -ne $coreRepoName -or $zipManifest.coreRepository -ne $coreRepoName -or
    $sidecar.fusionRepository -ne $repoName -or $zipManifest.fusionRepository -ne $repoName -or
    $sidecar.coreCommit -ne $coreHead -or $zipManifest.coreCommit -ne $coreHead -or
    $sidecar.fusionCommit -ne $fusionHead -or $zipManifest.fusionCommit -ne $fusionHead -or
    $sidecar.privateFusionIncluded -ne $true -or $sidecar.lcdDriverIncluded -ne $false -or
    $sidecar.guidedLcdToolIncluded -ne $true) {
    throw 'The ZIP manifest, sidecar, and clean pushed commits do not agree.'
}
if ($sidecar.installerSha256 -ne $ExpectedInstallerSha256 -or
    $sidecar.archiveSha256 -ne $ExpectedArchiveSha256) {
    throw 'The sidecar hashes do not match the independently recorded test hashes.'
}
$installerHash = Assert-Hash $installer $ExpectedInstallerSha256 'Installer'
$archiveHash = Assert-Hash $archive $ExpectedArchiveSha256 'Archive'
$sidecarHash = (Get-FileHash -LiteralPath $sidecarPath -Algorithm SHA256).Hash
Assert-RemoteTag $fusionHead

Write-Host "Validated existing private artifacts for $tag."
Write-Host "Core commit: $coreHead"
Write-Host "Fusion commit: $fusionHead"
Write-Host "Installer SHA-256: $installerHash"
Write-Host "Archive SHA-256: $archiveHash"
Write-Host "Sidecar SHA-256: $sidecarHash"
if (-not $Publish) {
    Write-Host 'No release was created. Pass -Publish after local installation and testing.'
    return
}

$existing = (& gh release view $tag --repo $repoName --json id --jq '.id' 2>&1)
if ($LASTEXITCODE -eq 0) {
    throw "Release $tag already exists. Refusing to replace its assets."
}
if (($existing -join "`n") -notmatch 'release not found') {
    throw "Cannot establish whether release $tag already exists."
}

# Recheck immediately before creating a private draft. A failure leaves no published release.
Assert-PrivateRepository
Assert-Origin $fusionRoot $repoName
if ((Get-CleanPushedHead $coreRoot) -ne $coreHead -or
    (Get-CleanPushedHead $fusionRoot) -ne $fusionHead) {
    throw 'A source revision changed after artifact validation.'
}
Assert-RemoteTag $fusionHead
Assert-Hash $installer $installerHash 'Installer' | Out-Null
Assert-Hash $archive $archiveHash 'Archive' | Out-Null
Assert-Hash $sidecarPath $sidecarHash 'Sidecar' | Out-Null

$notesPath = Join-Path $artifactsRoot "installer\release-notes-$Version.txt"
@(
    "OpenSPMouse personal release $Version",
    '',
    "Core commit: $coreHead",
    "Fusion add-in commit: $fusionHead",
    "Installer SHA-256: $installerHash",
    "Archive SHA-256: $archiveHash",
    '',
    'Private personal build with the desktop app and Autodesk Fusion add-in.',
    'The bundled Akeo-signed Zadig utility still requires guided MI_00 selection and administrator approval.',
    'Windows 10 and clean-machine installer validation are pending.'
) | Set-Content -LiteralPath $notesPath -Encoding utf8

& gh release create $tag --repo $repoName --title "OpenSPMouse $Version (personal)" `
    --notes-file $notesPath --draft --prerelease --latest=false --verify-tag
if ($LASTEXITCODE -ne 0) {
    throw 'Could not create the private draft release.'
}

& gh release upload $tag $archive $installer $sidecarPath --repo $repoName
if ($LASTEXITCODE -ne 0) {
    throw "Asset upload failed. Release $tag remains a draft; inspect it before retrying."
}

$release = Get-ReleaseFromGitHub
if ($release.draft -ne $true -or $release.prerelease -ne $true) {
    throw "Release $tag is not a draft prerelease; inspect it before proceeding."
}
$expectedAssets = @(
    @{ Path = $archive; Hash = $archiveHash },
    @{ Path = $installer; Hash = $installerHash },
    @{ Path = $sidecarPath; Hash = $sidecarHash }
)
Assert-ReleaseAssets $release $expectedAssets

Assert-PrivateRepository
Assert-Origin $fusionRoot $repoName
Assert-RemoteTag $fusionHead
Assert-Hash $installer $installerHash 'Installer' | Out-Null
Assert-Hash $archive $archiveHash 'Archive' | Out-Null
Assert-Hash $sidecarPath $sidecarHash 'Sidecar' | Out-Null
$release = Get-ReleaseFromGitHub
if ($release.draft -ne $true -or $release.prerelease -ne $true) {
    throw "Release $tag changed before publication; inspect the draft."
}
Assert-ReleaseAssets $release $expectedAssets
& gh release edit $tag --repo $repoName --draft=false
if ($LASTEXITCODE -ne 0) {
    throw "Assets verified but release $tag could not be published; it remains a draft."
}
$published = Get-ReleaseFromGitHub
if ($published.draft -ne $false -or $published.prerelease -ne $true) {
    throw "Release $tag needs inspection after publication."
}
Assert-ReleaseAssets $published $expectedAssets
Write-Host "Published verified private prerelease $tag."
