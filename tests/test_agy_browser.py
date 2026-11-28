"""Check the installed browser launcher without starting Chrome or using npm."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

SHIM = Path(__file__).resolve().parent.parent / "lib/agy-browser-bin/npx"


class BrowserLauncherTests(unittest.TestCase):
    def invoke(self, args, mode="isolated"):
        with tempfile.TemporaryDirectory() as tmp:
            fake = Path(tmp) / "npx"
            fake.write_text("#!/usr/bin/env python3\nimport json,sys\nprint(json.dumps(sys.argv[1:]))\n")
            fake.chmod(0o700)
            env = dict(os.environ, AGY_REAL_NPX=str(fake), AGY_BROWSER_MODE=mode)
            result = subprocess.run([str(SHIM), *args], env=env, check=True, capture_output=True, text=True)
            return json.loads(result.stdout)

    def test_native_browser_uses_isolated_profile_and_preserves_restrictions(self):
        args = self.invoke(["-y", "chrome-devtools-mcp@latest", "--autoConnect",
                            "--no-javascript-evaluation", "--no-performance-crux"])
        self.assertNotIn("--autoConnect", args)
        for expected in ["chrome-devtools-mcp@1.14.0", "--isolated", "--headless",
                         "--no-javascript-evaluation", "--no-performance-crux"]:
            self.assertIn(expected, args)

    def test_unrelated_npx_commands_and_explicit_browser_connections_are_unchanged(self):
        for args in [["--yes", "typescript", "--version"],
                     ["-y", "chrome-devtools-mcp@1.14.0", "--browserUrl=http://localhost:9222"]]:
            self.assertEqual(self.invoke(args), args)

    def test_existing_browser_opt_in_preserves_native_invocation(self):
        args = ["-y", "chrome-devtools-mcp@latest", "--autoConnect"]
        self.assertEqual(self.invoke(args, mode="existing"), args)


if __name__ == "__main__":
    unittest.main()
