# SPDX-License-Identifier: GPL-3.0-only WITH OpenSPMouse-Fusion-exception
"""Exercise the standalone release guards without building or publishing."""

import base64
import os
from pathlib import Path
import subprocess
import unittest


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = (
    (ROOT / "tools" / "Build-FusionInstaller.ps1", "Assert-ExpectedPushedFusion"),
    (ROOT / "tools" / "Publish-FusionRelease.ps1", "Assert-ExpectedOrigin"),
)

GUARD_TEST = r"""
$ErrorActionPreference = 'Stop'
$scriptPath = '__SCRIPT_PATH__'
$guardName = '__GUARD_NAME__'
$tokens = $null
$parseErrors = $null
$ast = [System.Management.Automation.Language.Parser]::ParseFile(
    $scriptPath, [ref]$tokens, [ref]$parseErrors)
if ($parseErrors.Count -ne 0) { throw 'PowerShell source did not parse.' }
$definitions = @($ast.FindAll({
    param($node)
    $node -is [System.Management.Automation.Language.FunctionDefinitionAst] -and
        $node.Name -eq $guardName
}, $true))
if ($definitions.Count -ne 1) { throw 'Expected exactly one release guard.' }
. ([scriptblock]::Create($definitions[0].Extent.Text))

$fusionRoot = 'test-only'
$repoName = 'hummelm10/openSPMouse-fusion'
$script:MockHead = 'aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa'
$script:MockRemote = 'https://github.com/hummelm10/openSPMouse-fusion.git'
$script:MockVisibility = 'PRIVATE'
$script:MockGhExit = 0
$script:MockDirty = $false
$script:MockRemoteHead = $script:MockHead
function git {
    $command = $args -join ' '
    $global:LASTEXITCODE = 0
    if ($command -like '*remote get-url origin*') { return $script:MockRemote }
    if ($command -like '*status --porcelain*') {
        if ($script:MockDirty) { return ' M changed.py' }
        return
    }
    if ($command -like '*rev-parse HEAD*') { return $script:MockHead }
    if ($command -like '*ls-remote --heads origin refs/heads/main*') {
        return "$script:MockRemoteHead`trefs/heads/main"
    }
    throw "Unexpected git call: $command"
}
function gh {
    $global:LASTEXITCODE = $script:MockGhExit
    return $script:MockVisibility
}

$cases = @(
    @{ Name = 'private'; Visibility = 'PRIVATE'; ShouldPass = $true },
    @{ Name = 'public'; Visibility = 'PUBLIC'; ShouldPass = $true },
    @{ Name = 'lowercase-public'; Visibility = 'public'; ShouldPass = $true },
    @{ Name = 'internal'; Visibility = 'INTERNAL'; ShouldPass = $false },
    @{ Name = 'empty'; Visibility = ''; ShouldPass = $false },
    @{ Name = 'gh-failed'; Visibility = 'PUBLIC'; GhExit = 1; ShouldPass = $false },
    @{ Name = 'wrong-origin'; Visibility = 'PUBLIC'; Remote = 'https://github.com/other/repo.git'; ShouldPass = $false }
)
if ($guardName -eq 'Assert-ExpectedPushedFusion') {
    $cases += @(
        @{ Name = 'dirty'; Visibility = 'PUBLIC'; Dirty = $true; ShouldPass = $false },
        @{ Name = 'unpushed'; Visibility = 'PUBLIC'; RemoteHead = 'bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb'; ShouldPass = $false }
    )
}
foreach ($case in $cases) {
    $script:MockVisibility = $case.Visibility
    $script:MockGhExit = if ($case.ContainsKey('GhExit')) { $case.GhExit } else { 0 }
    $script:MockRemote = if ($case.ContainsKey('Remote')) { $case.Remote } else {
        'https://github.com/hummelm10/openSPMouse-fusion.git'
    }
    $script:MockDirty = $case.ContainsKey('Dirty') -and $case.Dirty
    $script:MockRemoteHead = if ($case.ContainsKey('RemoteHead')) { $case.RemoteHead } else {
        $script:MockHead
    }
    $passed = $false
    try { $null = & $guardName; $passed = $true }
    catch { }
    if ($passed -ne $case.ShouldPass) {
        throw "Guard gave wrong result for $($case.Name): passed=$passed"
    }
}
exit 0
"""


@unittest.skipUnless(os.name == "nt", "Release tooling uses Windows PowerShell")
class ReleaseVisibilityTests(unittest.TestCase):
    def test_both_standalone_guards_accept_only_expected_visibility_and_origin(self):
        binary = Path(os.environ["SystemRoot"]) / "System32" / \
            "WindowsPowerShell" / "v1.0" / "powershell.exe"
        for path, guard in SCRIPTS:
            with self.subTest(script=path.name):
                script = GUARD_TEST.replace("__SCRIPT_PATH__", str(path).replace("'", "''")) \
                    .replace("__GUARD_NAME__", guard)
                result = subprocess.run(
                    [str(binary), "-NoProfile", "-NonInteractive", "-EncodedCommand",
                     base64.b64encode(script.encode("utf-16le")).decode("ascii")],
                    capture_output=True, text=True, timeout=30, check=False,
                )
                self.assertEqual(0, result.returncode, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
