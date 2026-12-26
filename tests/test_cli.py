"""Check command aliases and their dispatch without real Windows side effects."""
import contextlib
import datetime as dt
import io
import tempfile
import unittest
from unittest.mock import patch

import controller as cli
from core import Controller, ControlError, Store
from test_core import FakeScheduler


class AliasTests(unittest.TestCase):
    def test_all_equivalent_spellings(self):
        groups = [
            (["30"], [[], ["start"], ["30"], ["start", "30"]]),
            (["20"], [["20"], ["start", "20"]]),
            (["20", "0"], [
                ["20", "no"], ["20", "noswitch"], ["20", "0"], ["20", "no-switch"],
                ["20", "no", "switch"], ["20", "--no-switch"],
                ["start", "20", "noswitch"], ["START", "20", "NO", "SWITCH"],
            ]),
            (["30", "2"], [["30", "2"], ["start", "30", "2"]]),
            (["status"], [["s"], ["status"], ["S"], ["STATUS"]]),
            (["cancel"], [["c"], ["cancel"]]),
            (["+10"], [["+10"], ["e", "10"], ["extend", "10"]]),
            (["-5"], [["-5"], ["r", "5"], ["reduce", "5"]]),
            (["hibernate"], [["h"], ["hibernate"]]),
            (["log"], [["lg"], ["log"], ["history"]]),
            (["limit", "60"], [["l", "60"], ["limit", "60"]]),
            (["limit", "off"], [["l", "OFF"], ["limit", "off"]]),
            (["voice", "en"], [["v", "EN"], ["voice", "en"]]),
            (["voice", "kn"], [["v", "kn"], ["voice", "kn"]]),
            (["voice", "off"], [["v", "off"], ["voice", "off"]]),
            (["warnings", "on"], [["w", "ON"], ["warnings", "on"]]),
            (["warnings", "off"], [["w", "off"], ["warnings", "off"]]),
            (["pin", "set"], [["p", "s"], ["p", "set"], ["pin", "s"], ["pin", "set"]]),
            (["pin", "off"], [["p", "off"], ["pin", "off"]]),
            (["allow", "list"], [["a", "ls"], ["a", "list"], ["allow", "ls"], ["allow", "list"], ["allowlist", "list"]]),
            (["allow", "add", "Example.COM"], [["a", "add", "Example.COM"], ["allow", "add", "Example.COM"]]),
            (["allow", "remove", "example.com"], [["a", "rm", "example.com"], ["allow", "rm", "example.com"], ["a", "remove", "example.com"], ["allow", "remove", "example.com"]]),
            (["allow", "on"], [["a", "on"], ["allow", "on"]]),
            (["allow", "off"], [["a", "off"], ["allow", "off"]]),
            (["dashboard", "password"], [["d", "pw"], ["dashboard", "pw"], ["d", "password"], ["dashboard", "password"]]),
            (["dashboard"], [["d"], ["dashboard"], ["d", "start"], ["dashboard", "start"]]),
            (["dashboard", "stop"], [["d", "x"], ["dashboard", "x"], ["d", "stop"], ["dashboard", "stop"]]),
            (["tray"], [["t"], ["tray"]]),
            (["bridge", "stop"], [["b", "x"], ["bridge", "x"], ["b", "stop"], ["bridge", "stop"]]),
            (["help"], [[x] for x in ["help", "?", "-h", "--help", "/?"]]),
        ]
        for expected, forms in groups:
            for form in forms:
                with self.subTest(form=form):
                    self.assertEqual(cli.normalize_args(form), expected)

    def test_invalid_explicit_operations(self):
        for args in [["extend"], ["e", "-10"], ["reduce", "0"], ["r", "5", "extra"], ["start", "h"], ["start", "-5"]]:
            with self.subTest(args=args), self.assertRaises(ControlError):
                cli.normalize_args(args)

    def test_help_has_no_controller_side_effects(self):
        for command in ["help", "?", "-h", "--help", "/?"]:
            with self.subTest(command=command), patch.object(cli, "Controller") as create, contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(cli.main([command]), 0)
                self.assertIn("kids hibernate", out.getvalue())
                create.assert_not_called()


class DispatchTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.scheduler = FakeScheduler()
        self.control = Controller(Store(self.tmp.name), self.scheduler, lambda: dt.datetime(2026, 12, 26, 12).timestamp())
        self.addCleanup(patch.stopall)
        patch.object(cli, "Controller", return_value=self.control).start()
        patch.object(cli, "ensure_bridge").start()

    def run_cli(self, *args, expect=0):
        with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()):
            code = cli.main(list(args))
        self.assertEqual(code, expect, args)
        return out.getvalue()

    def test_start_and_adjust_short_and_full(self):
        self.run_cli("start", "20", "no-switch")
        self.assertEqual(self.control.status()["allowedSwitches"], 0)
        self.run_cli("e", "10")
        self.assertEqual(self.control.status()["remainingSeconds"], 30 * 60)
        self.run_cli("reduce", "5")
        self.assertEqual(self.control.status()["remainingSeconds"], 25 * 60)
        self.run_cli("+5")
        self.run_cli("r", "5")
        self.run_cli("extend", "5")
        self.run_cli("-5")
        self.assertEqual(self.control.status()["remainingSeconds"], 25 * 60)

    def test_status_cancel_hibernate_short_and_full(self):
        for status in ["s", "status"]:
            for cancel in ["c", "cancel"]:
                self.run_cli("20")
                self.assertIn("Timer ACTIVE", self.run_cli(status))
                self.assertIn("Timer INACTIVE", self.run_cli(cancel))
                self.assertIsNone(self.scheduler.deadline)
        for hibernate in ["h", "hibernate"]:
            self.run_cli("20")
            self.run_cli(hibernate)
            self.assertEqual(self.control.status()["remainingSeconds"], 5)

    def test_settings_and_read_only_shortcuts(self):
        for command in ["l", "limit"]:
            self.run_cli(command, "60")
            self.assertEqual(self.control.status()["dailyLimit"], 60)
            self.run_cli(command, "off")
            self.assertEqual(self.control.status()["dailyLimit"], 0)
        for command in ["v", "voice"]:
            self.run_cli(command, "KN")
            self.assertEqual(self.control.status()["voice"], "kn")
            self.run_cli(command, "off")
        for command in ["w", "warnings"]:
            self.run_cli(command, "off")
            self.assertFalse(self.control.status()["warnings"])
            self.run_cli(command, "on")
        for command in ["lg", "log", "history"]:
            self.assertIn("Daily session usage", self.run_cli(command))
        self.run_cli("a", "add", "example.com")
        self.assertIn("example.com", self.run_cli("a", "ls"))
        self.run_cli("allow", "rm", "example.com")
        self.assertNotIn("example.com", self.run_cli("allow", "list"))
        self.run_cli("a", "on")
        self.assertTrue(self.control.status()["allowlistEnabled"])
        self.run_cli("allow", "off")
        self.assertFalse(self.control.status()["allowlistEnabled"])

    def test_pin_and_dashboard_password_aliases(self):
        with patch.object(cli, "new_secret", return_value={"digest": "test", "salt": "test"}), patch.object(cli, "authorize"):
            self.run_cli("p", "s")
            self.assertTrue(self.control.status()["pinEnabled"])
            self.run_cli("pin", "off")
            self.assertFalse(self.control.status()["pinEnabled"])
            self.run_cli("pin", "set")
            self.run_cli("p", "off")
            self.run_cli("d", "pw")
            self.assertTrue(self.control.status()["dashboardConfigured"])
            self.run_cli("dashboard", "password")

    def test_mutating_aliases_cannot_bypass_pin(self):
        self.control.start(20)
        self.control.setting("pin_hash", {"digest": "test", "salt": "test"})
        with patch.object(cli.getpass, "getpass", return_value="incorrect"), patch.object(cli, "verify_secret", return_value=False):
            for args in [("c",), ("cancel",), ("h",), ("hibernate",), ("e", "10"), ("extend", "10"), ("p", "off"), ("pin", "off"), ("a", "on"), ("allow", "on"), ("d", "x"), ("b", "x")]:
                self.run_cli(*args, expect=1)
            self.assertEqual(self.control.status()["remainingSeconds"], 20*60)
            self.assertTrue(self.control.status()["pinEnabled"])

    def test_dashboard_tray_and_bridge_aliases(self):
        self.control.setting("dashboard_hash", {"digest": "test", "salt": "test"})
        with patch.object(cli, "request_local", return_value={"version": cli.VERSION}) as req, patch.object(cli, "launch") as launch, patch("importlib.util.find_spec", return_value=True):
            for args in [("d",), ("dashboard", "start"), ("dashboard",)]:
                self.assertIn("Dashboard:", self.run_cli(*args))
            for args in [("d", "x"), ("dashboard", "stop")]:
                self.run_cli(*args)
                req.assert_called_with(cli.DASHBOARD_PORT, "/stop", "POST")
            for args in [("b", "x"), ("bridge", "stop")]:
                self.run_cli(*args)
                req.assert_called_with(cli.PORT, "/stop", "POST")
            for command in ["t", "tray"]:
                self.run_cli(command)
                launch.assert_called_with("tray.py")


if __name__ == "__main__":
    unittest.main()
