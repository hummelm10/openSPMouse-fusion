# SPDX-License-Identifier: GPL-3.0-only WITH OpenSPMouse-Fusion-exception
"""Exercise the exact PowerShell probe embedded in both Fusion installers."""

import os
from pathlib import Path
import re
import subprocess
import sys
import unittest
import uuid


ROOT = Path(__file__).resolve().parents[1]
INSTALLERS = (
    ROOT / "packaging" / "OpenSPMouse-Fusion.iss",
    ROOT / "packaging" / "OpenSPMouse-Personal.iss",
)


def probe_script(installer: Path) -> str:
    text = installer.read_text(encoding="utf-8")
    match = re.search(r"FusionProbeScript\s*=\s*'((?:[^']|'')*)';", text)
    if not match:
        raise AssertionError(f"Missing process probe in {installer.name}")
    if "Result := RequireFusionClosed('installing')" not in text or \
            "RequireFusionClosed('uninstalling')" not in text:
        raise AssertionError(f"Guard does not cover install and uninstall: {installer.name}")
    return match.group(1).replace("''", "'")


@unittest.skipUnless(os.name == "nt", "Installer uses Windows PowerShell")
class InstallerProcessGuardTests(unittest.TestCase):
    def powershell(self, script: str) -> int:
        binary = Path(os.environ["SystemRoot"]) / "System32" / \
            "WindowsPowerShell" / "v1.0" / "powershell.exe"
        result = subprocess.run(
            [str(binary), "-NoProfile", "-NonInteractive", "-Command", script],
            capture_output=True, text=True, timeout=15, check=False,
        )
        return result.returncode

    def test_both_installers_use_identical_probe(self):
        self.assertEqual(probe_script(INSTALLERS[0]), probe_script(INSTALLERS[1]))

    def test_probe_distinguishes_closed_running_and_failed_checks(self):
        script = probe_script(INSTALLERS[0])
        absent = "NotRunning" + uuid.uuid4().hex[:15]
        self.assertEqual(0, self.powershell(script.replace("Fusion360", absent)))
        running = Path(sys.executable).stem
        self.assertEqual(9, self.powershell(script.replace("Fusion360", running)))
        self.assertEqual(20, self.powershell(
            script.replace("Fusion360", running).replace(
                "Get-Process", "OpenSPMouseMissingProcessCmdlet")))


if __name__ == "__main__":
    unittest.main()
