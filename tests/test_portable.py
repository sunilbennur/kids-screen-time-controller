"""Test the portable entry point, stable assets and detached worker dispatch."""
import contextlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import core
import portable

class PortableTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name) / "portable"
        self.store = core.Store(Path(self.temp.name) / "state")

    def setup_files(self):
        return portable.prepare_portable(self.home, core.ROOT, self.store)

    def test_setup_persists_credentials_and_copies_only_whitelisted_files(self):
        dest = self.setup_files()
        cfg = json.loads((self.home / "bridge_config.json").read_text())
        self.assertGreaterEqual(len(cfg["token"]), 32)
        self.assertEqual(set(p.name for p in dest.iterdir()), set(portable.ASSET_NAMES) | {"config.js"})
        self.assertIn(cfg["token"], (dest / "config.js").read_text())
        for name in portable.ASSET_NAMES:
            self.assertEqual((dest / name).read_bytes(), (core.ROOT / "extension" / name).read_bytes())
        self.setup_files()
        self.assertEqual(json.loads((self.home / "bridge_config.json").read_text()), cfg)

    def test_invalid_token_is_not_silently_replaced(self):
        self.home.mkdir()
        (self.home / "bridge_config.json").write_text('{"token":"invalid"}')
        with self.assertRaises(core.ControlError):
            self.setup_files()
        self.assertEqual(json.loads((self.home / "bridge_config.json").read_text())["token"], "invalid")

    def test_config_separate_from_script_mode(self):
        self.setup_files()
        with patch.object(core, "PORTABLE_MODE", True), patch.object(core, "PORTABLE_HOME", self.home):
            self.assertEqual(core.config()["token"], json.loads((self.home / "bridge_config.json").read_text())["token"])

    def test_frozen_child_is_independent_and_no_shell(self):
        self.home.mkdir()
        with patch.object(core, "PORTABLE_MODE", True), patch.object(core, "FROZEN", True), patch.object(core, "PORTABLE_HOME", self.home), patch.object(core.subprocess, "Popen") as popen:
            core.launch("warning.py", "session", 123, "final", 124, "off")
            args, kwargs = popen.call_args
            self.assertEqual(args[0], [sys.executable, "--worker", "warning", "session", "123", "final", "124", "off"])
            self.assertEqual(kwargs["env"]["PYINSTALLER_RESET_ENVIRONMENT"], "1")
            self.assertEqual(kwargs["cwd"], str(self.home))
            self.assertNotIn("shell", kwargs)
            with self.assertRaises(core.ControlError):
                core.launch("unknown.py")

    def test_script_launch_unchanged(self):
        with patch.object(core, "PORTABLE_MODE", False), patch.object(core.subprocess, "Popen") as popen:
            core.launch("bridge.py")
            self.assertEqual(popen.call_args.args[0], [sys.executable, str(core.ROOT / "bridge.py")])

    def test_source_portable_worker_dispatch(self):
        self.home.mkdir()
        with patch.object(core, "PORTABLE_MODE", True), patch.object(core, "FROZEN", False), patch.object(core, "PORTABLE_HOME", self.home), patch.object(core.subprocess, "Popen") as popen:
            core.launch("bridge.py")
            self.assertEqual(popen.call_args.args[0], [sys.executable, str(core.ROOT / "portable.py"), "--worker", "bridge"])

    def test_interactive_console_and_direct_cli_modes(self):
        with patch.object(core, "PORTABLE_MODE", False), patch.object(portable, "prepare_portable", return_value=self.home / "extension"), patch.object(portable.controller, "main", return_value=0) as cli, patch("builtins.input", side_effect=["", "kids s", "20 no", "kids cancel", "exit"]), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(portable.main([]), 0)
            self.assertEqual([c.args[0] for c in cli.call_args_list], [["s"], ["20", "no"], ["cancel"]])
            self.assertEqual(portable.main(["start", "20", "no"]), 0)
            cli.assert_called_with(["start", "20", "no"])

    def test_console_quotes_and_no_arbitrary_dispatch(self):
        self.assertEqual(portable.parse_console_line('kids.exe 20 "no switch"'), ["20", "no switch"])
        self.assertEqual(portable.parse_console_line("kids STATUS"), ["STATUS"])
        self.assertEqual(portable.parse_console_line("not-a-command ; dir"), ["not-a-command", ";", "dir"])
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(portable.worker("other", []), 1)
            self.assertEqual(portable.worker("bridge", ["extra"]), 1)
            self.assertEqual(portable.worker("warning", []), 1)

    def test_help_does_not_initialize_config(self):
        with patch.object(core, "PORTABLE_MODE", False), patch.object(portable, "prepare_portable") as setup, contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(portable.main(["help"]), 0)
            self.assertIn("bare kids.exe opens the console", out.getvalue())
            setup.assert_not_called()

    def test_worker_uses_explicit_function(self):
        with patch.object(core, "config", return_value={"token":"fake"}), patch("bridge.main", return_value=0) as bridge, patch("dashboard.main", return_value=0) as dashboard, patch("warning.main") as warning, patch("tray.main") as tray:
            self.assertEqual(portable.worker("bridge", []), 0)
            self.assertEqual(portable.worker("dashboard", []), 0)
            self.assertEqual(portable.worker("tray", []), 0)
            args = ["session", "123", "final", "124", "off"]
            self.assertEqual(portable.worker("warning", args), 0)
            bridge.assert_called_once_with()
            dashboard.assert_called_once_with()
            tray.assert_called_once_with()
            warning.assert_called_once_with(args)

if __name__ == "__main__":
    unittest.main()
