from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import update_termux as updater


class TermuxUpdateTest(unittest.TestCase):
    def test_upgrade_keeps_local_data(self):
        with tempfile.TemporaryDirectory() as home:
            root = Path(home).resolve() / "XenoverseAI"
            root.mkdir()
            (root / "auth_info").mkdir()
            env = "XENO_AI_PROVIDER=gemini\nXENO_AI_API_KEY=old\nXENO_FALLBACK_ENABLED=false\n"
            (root / ".env.termux").write_text(env)
            (root / "webhook_xeno.py").write_text("previous")
            for name in ("auth_info/creds.json", "XenoMemory.json", "XenoAi.js"):
                (root / name).write_text("keep")
            with patch.dict("os.environ", {"XENO_DIR": str(root)}), patch("getpass.getpass", return_value="gsk_test"), patch("builtins.input", return_value=""):
                updater.install(updater.find_install(), updater.configure(env))
            current = (root / ".env.termux").read_text()
            self.assertIn("XENO_AI_API_KEY=old", current)
            self.assertEqual(current.count("XENO_FALLBACK_ENABLED="), 1)
            self.assertIn("XENO_FALLBACK_ENABLED=true", current)
            self.assertTrue((root / "text_failover.py").exists())
            for name in ("auth_info/creds.json", "XenoMemory.json", "XenoAi.js"):
                self.assertEqual((root / name).read_text(), "keep")
            backup = next(root.parent.glob(".xeno-backup-*"))
            self.assertEqual((backup / ".env.termux").read_text(), env)

    def test_skip_preserves_env(self):
        env = "XENO_AI_PROVIDER=gemini\n"
        with patch("getpass.getpass", return_value=""):
            self.assertEqual(updater.configure(env), env)
