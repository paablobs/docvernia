"""Model-free unit checks for the opt-in verification harness, not the RAG model."""

import io
import json
import os
import signal
import socket
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, Mock, patch

import verify_clean as harness


class CleanHarnessTests(unittest.TestCase):
    def test_require_never_silently_accepts(self):
        harness.require(True, "ok")
        with self.assertRaisesRegex(RuntimeError, "sentinel"):
            harness.require(False, "sentinel")

    def test_hash_reads_bytes_without_normalizing_crlf(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "text"
            path.write_bytes(b"a\r\n")
            first = harness.sha(path)
            path.write_bytes(b"a\n")
            self.assertNotEqual(first, harness.sha(path))

    def test_atomic_json_and_unicode(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "report.json"
            value = {"status": "running", "text": "instalación"}
            harness.save(path, value)
            self.assertEqual(json.loads(path.read_text()), value)
            self.assertFalse(path.with_suffix(".tmp").exists())

    def test_nonfinite_json_rejected(self):
        with tempfile.TemporaryDirectory() as directory, self.assertRaises(ValueError):
            harness.save(Path(directory) / "report.json", {"x": float("nan")})

    def test_command_success_logs(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            seconds = harness.execute(
                [sys.executable, "-c", "print('ok')"],
                root,
                os.environ.copy(),
                root / "log",
                5,
            )
            self.assertGreaterEqual(seconds, 0)
            self.assertEqual((root / "log").read_text().strip(), "ok")

    def test_command_error_is_not_success(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with self.assertRaisesRegex(RuntimeError, "command failed \\(7\\)"):
                harness.execute(
                    [sys.executable, "-c", "raise SystemExit(7)"],
                    root,
                    os.environ.copy(),
                    root / "log",
                    5,
                )

    def test_timeout_terminates_owned_process(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with self.assertRaises(subprocess.TimeoutExpired):
                harness.execute(
                    [sys.executable, "-c", "import time; time.sleep(60)"],
                    root,
                    os.environ.copy(),
                    root / "log",
                    0.2,
                )

    def test_stop_accepts_process_already_terminated_by_signal(self):
        process = subprocess.Popen(
            [sys.executable, "-c", "import time; time.sleep(60)"],
            start_new_session=True,
        )
        os.killpg(process.pid, signal.SIGTERM)
        process.wait(timeout=5)
        harness.stop(process)
        self.assertEqual(process.returncode, -signal.SIGTERM)

    def test_stop_handles_exit_race(self):
        process = Mock(pid=123, poll=Mock(return_value=None))
        with patch.object(harness.os, "killpg", side_effect=ProcessLookupError):
            harness.stop(process)
        process.wait.assert_called_once_with(timeout=10)

    def assert_descendant_is_killed(self, leader_ending):
        """The descendant ignores SIGTERM and outlives its group leader."""
        stubborn = (
            "import os, signal, time\n"
            "signal.signal(signal.SIGTERM, signal.SIG_IGN)\n"
            "print(os.getpid(), flush=True)\n"
            "time.sleep(60)\n"
        )
        leader = (
            "import subprocess, sys, time\n"
            f"child = subprocess.Popen([sys.executable, '-c', {stubborn!r}],"
            " stdout=subprocess.PIPE, text=True)\n"
            "print(child.stdout.readline(), flush=True)\n" + leader_ending
        )
        process = subprocess.Popen(
            [sys.executable, "-c", leader],
            stdout=subprocess.PIPE,
            text=True,
            start_new_session=True,
        )
        descendant = int(process.stdout.readline())
        try:
            if not leader_ending:
                process.wait(timeout=5)
            os.kill(descendant, 0)  # Alive before cleanup.
            with patch.object(harness, "TERMINATE_SECONDS", 0.5):
                harness.stop(process)
            self.assertIsNotNone(process.returncode)
            with self.assertRaises(ProcessLookupError):
                os.kill(descendant, 0)
        finally:
            process.stdout.close()
            try:
                os.kill(descendant, signal.SIGKILL)
            except ProcessLookupError:
                pass

    def test_stop_kills_descendant_when_leader_obeys_sigterm(self):
        self.assert_descendant_is_killed("time.sleep(60)\n")

    def test_stop_kills_descendant_when_leader_already_exited(self):
        self.assert_descendant_is_killed("")

    def test_port_preflight_rejects_listener_without_touching_it(self):
        with socket.socket() as listener:
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            listener.bind(("127.0.0.1", 0))
            listener.listen()
            with self.assertRaises(OSError):
                harness.require_port_free(listener.getsockname()[1])
            self.assertGreater(listener.fileno(), -1)

    def test_port_preflight_allows_unused_port(self):
        harness.require_port_free(0)

    def test_port_preflight_allows_own_closed_connection(self):
        with socket.socket() as listener, socket.socket() as client:
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            listener.settimeout(2)
            client.settimeout(2)
            listener.bind(("127.0.0.1", 0))
            listener.listen()
            port = listener.getsockname()[1]
            client.connect(("127.0.0.1", port))
            accepted, _ = listener.accept()
            with accepted:
                accepted.shutdown(socket.SHUT_WR)
                self.assertEqual(client.recv(1), b"")
            client.close()
        harness.require_port_free(port)

    def test_local_opener_rejects_redirect_before_following_location(self):
        from email.message import Message

        opener = harness.local_opener()
        headers = Message()
        headers["Location"] = "http://127.0.0.1/other"
        request = harness.urllib.request.Request("http://127.0.0.1/start")
        with patch.object(opener, "open") as follow:
            with self.assertRaises(harness.urllib.error.HTTPError) as caught:
                opener.error("http", request, io.BytesIO(), 302, "Found", headers)
            self.assertEqual(caught.exception.code, 302)
            follow.assert_not_called()

    def test_answer_is_checkpointed_before_validation(self):
        response = MagicMock(status=200)
        response.__enter__.return_value = response
        response.read.return_value = b"not JSON"
        opener = Mock(open=Mock(return_value=response))
        with tempfile.TemporaryDirectory() as directory:
            checkpoint = Path(directory) / "ask.json"
            with (
                patch.object(
                    harness.urllib.request, "build_opener", return_value=opener
                ),
                self.assertRaises(json.JSONDecodeError),
            ):
                harness.fetch("/ask", {"query": "test"}, checkpoint)
            self.assertEqual(
                json.loads(checkpoint.read_text())["body_utf8"], "not JSON"
            )

    def test_http_error_body_is_checkpointed_without_retry(self):
        error = harness.urllib.error.HTTPError(
            "http://127.0.0.1:8000/ask",
            503,
            "unavailable",
            {},
            io.BytesIO(b'{"code":"ERROR"}'),
        )
        opener = Mock(open=Mock(side_effect=error))
        with tempfile.TemporaryDirectory() as directory:
            checkpoint = Path(directory) / "ask.json"
            with (
                patch.object(
                    harness.urllib.request, "build_opener", return_value=opener
                ),
                self.assertRaisesRegex(RuntimeError, "HTTP status not 200"),
            ):
                harness.fetch("/ask", {"query": "test"}, checkpoint)
            saved = json.loads(checkpoint.read_text())
            self.assertEqual(saved["http_status"], 503)
            self.assertEqual(json.loads(saved["body_utf8"]), {"code": "ERROR"})
            opener.open.assert_called_once()

    def test_transport_error_is_retained_without_retry(self):
        opener = Mock(open=Mock(side_effect=TimeoutError))
        with tempfile.TemporaryDirectory() as directory:
            checkpoint = Path(directory) / "ask.json"
            with (
                patch.object(
                    harness.urllib.request, "build_opener", return_value=opener
                ),
                self.assertRaises(TimeoutError),
            ):
                harness.fetch("/ask", {"query": "test"}, checkpoint)
            self.assertEqual(
                json.loads(checkpoint.read_text())["error_type"], "TimeoutError"
            )
            opener.open.assert_called_once()

    def test_body_read_errors_retain_known_status_without_retry(self):
        for error in (TimeoutError(), harness.http.client.IncompleteRead(b"partial")):
            with self.subTest(error=type(error).__name__):
                response = MagicMock(status=200)
                response.__enter__.return_value = response
                response.read.side_effect = error
                opener = Mock(open=Mock(return_value=response))
                with tempfile.TemporaryDirectory() as directory:
                    checkpoint = Path(directory) / "ask.json"
                    with (
                        patch.object(
                            harness.urllib.request, "build_opener", return_value=opener
                        ),
                        self.assertRaises(type(error)),
                    ):
                        harness.fetch("/ask", {"query": "test"}, checkpoint)
                    saved = json.loads(checkpoint.read_text())
                    self.assertEqual(saved["http_status"], 200)
                    self.assertTrue(saved["body_read_incomplete"])
                    self.assertEqual(saved["error_type"], type(error).__name__)
                    response.read.assert_called_once()
                    opener.open.assert_called_once()

    def test_explicit_opt_in_and_no_optimization(self):
        script = str(Path(harness.__file__).resolve())
        result = subprocess.run(
            [sys.executable, script], check=False, capture_output=True, text=True
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("requires --run", result.stderr)
        result = subprocess.run(
            [sys.executable, "-O", script, "--run"],
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("do not run optimized", result.stderr)
        self.assertNotIn("Workspace", result.stdout)


if __name__ == "__main__":
    unittest.main()
