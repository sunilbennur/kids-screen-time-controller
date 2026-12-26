"""Exercise specific bridge startup failures rather than a generic timeout."""
import contextlib
import io
import socket
from http.server import BaseHTTPRequestHandler
import tempfile
import unittest
import urllib.error
from unittest.mock import Mock, patch
from pathlib import Path

import core
import controller as cli

class BridgeStartupTests(unittest.TestCase):
    def test_old_http_server_never_launches_second_bridge(self):
        for code in (401, 403, 404, 501):
            with self.subTest(code=code), patch.object(cli, "request_local", side_effect=urllib.error.HTTPError(
                    "http://127.0.0.1:47632/health", code, "test", {}, None)), patch.object(cli, "launch") as start:
                with self.assertRaisesRegex(core.ControlError, "Port 47632"):
                    cli.ensure_bridge()
                start.assert_not_called()

    def test_conflicting_version_never_launches(self):
        with patch.object(cli, "request_local", return_value={"version":"2.1.0-preview"}), patch.object(cli, "launch") as start:
            with self.assertRaisesRegex(core.ControlError, "different bridge version"):
                cli.ensure_bridge()
            start.assert_not_called()

    def test_invalid_health_and_open_port(self):
        with patch.object(cli, "request_local", side_effect=ValueError("invalid JSON")), patch.object(cli.socket, "create_connection"), patch.object(cli, "EXISTING_BRIDGE_GRACE_SECONDS", 0), patch.object(cli, "launch") as start:
            with self.assertRaisesRegex(core.ControlError, "valid bridge health"):
                cli.ensure_bridge()
            start.assert_not_called()

    def test_free_port_then_ready(self):
        process = Mock()
        with patch.object(cli, "bridge_probe", side_effect=[("offline", "no bridge"), ("ready", "connected")]), patch.object(cli, "launch", return_value=process) as start, patch.object(cli.time, "sleep"):
            cli.ensure_bridge()
            start.assert_called_once_with("bridge.py")

    def test_open_port_with_transient_health_failure_is_unready(self):
        with patch.object(cli, "request_local", side_effect=TimeoutError("startup delay")), patch.object(cli.socket, "create_connection"):
            status, detail = cli.bridge_probe()
            self.assertEqual(status, "unready")
            self.assertIn("not returned valid bridge health", detail)

    def test_new_worker_waits_through_unready_probe(self):
        process = Mock()
        process.poll.return_value = None
        probes = [("offline", "no bridge"), ("unready", "initializing"),
                  ("unready", "initializing"), ("ready", "connected")]
        with patch.object(cli, "bridge_probe", side_effect=probes) as probe, patch.object(cli, "launch", return_value=process) as start, patch.object(cli.time, "sleep"):
            cli.ensure_bridge()
            self.assertEqual(probe.call_count, 4)
            self.assertEqual(process.poll.call_count, 2)
            start.assert_called_once_with("bridge.py")

    def test_existing_unready_bridge_becomes_ready_without_launch(self):
        with patch.object(cli, "bridge_probe", side_effect=[("unready", "initializing"), ("ready", "connected")]), patch.object(cli, "launch") as start, patch.object(cli.time, "sleep"):
            cli.ensure_bridge()
            start.assert_not_called()

    def test_hard_conflict_after_launch_is_not_retried(self):
        process = Mock()
        process.poll.return_value = None
        with patch.object(cli, "bridge_probe", side_effect=[("offline", "no bridge"), ("conflict", "different token")]), patch.object(cli, "launch", return_value=process) as start, patch.object(cli.time, "sleep"):
            with self.assertRaisesRegex(core.ControlError, "different token"):
                cli.ensure_bridge()
            start.assert_called_once_with("bridge.py")

    def test_child_exit_reports_exit_code(self):
        process = Mock()
        process.poll.return_value = 17
        with patch.object(cli, "bridge_probe", return_value=("offline", "no bridge")), patch.object(cli, "launch", return_value=process), patch.object(cli.time, "sleep"), patch.object(core, "log"):
            with self.assertRaisesRegex(core.ControlError, "exited with code 17"):
                cli.ensure_bridge()

    def test_launch_error_is_reported(self):
        with patch.object(cli, "bridge_probe", return_value=("offline", "no bridge")), patch.object(cli, "launch", side_effect=OSError("access denied")), patch.object(core, "log"):
            with self.assertRaisesRegex(core.ControlError, "access denied"):
                cli.ensure_bridge()

    def test_worker_output_redirected_to_local_file(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(core,"STATE_DIR",Path(temp)), patch.object(core,"PORTABLE_MODE",False), patch.object(core.subprocess,"Popen") as popen:
            popen.return_value.pid=123
            core.launch("bridge.py")
            self.assertEqual(popen.call_args.kwargs["stderr"], core.subprocess.STDOUT)
            self.assertIn("starting bridge", (Path(temp)/"worker-bridge.log").read_text())
            self.assertIn("worker PID 123", (Path(temp)/"bridge.log").read_text())

    def test_status_shortcuts_do_not_start_or_cancel(self):
        with patch.object(cli,"bridge_probe",return_value=("ready","Bridge connected (test).")), patch.object(cli,"Controller") as control, patch.object(cli,"launch") as start:
            for args in (["diag"],["doctor"],["b","s"],["bridge","status"]):
                with contextlib.redirect_stdout(io.StringIO()) as out:
                    self.assertEqual(cli.main(args),0)
                    self.assertIn("READY: Bridge connected",out.getvalue())
            control.assert_not_called()
            start.assert_not_called()

    def test_listener_is_exclusive(self):
        with core.ExclusiveLoopbackServer(("127.0.0.1", 0), BaseHTTPRequestHandler) as server:
            address = server.server_address
            with self.assertRaises(OSError):
                other = core.ExclusiveLoopbackServer(address, BaseHTTPRequestHandler)
                other.server_close()
            # Simulate the old server's SO_REUSEADDR behavior against the new listener.
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as old_socket:
                old_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                with self.assertRaises(OSError):
                    old_socket.bind(address)

    def test_instance_lock_separate_from_controller_lock(self):
        with tempfile.TemporaryDirectory() as temp:
            store = core.Store(temp)
            with store.lock(timeout=.1,name="bridge-instance.lock"):
                # Acquiring the state lock must still be possible while serving requests.
                with store.lock(timeout=.1):
                    pass
                with self.assertRaises(core.ControlError):
                    with core.Store(temp).lock(timeout=.1,name="bridge-instance.lock"):
                        pass
