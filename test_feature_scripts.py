"""Exercise every feature entry point without network access."""

import contextlib
import io
from pathlib import Path
import runpy
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parent


class FeatureScriptTests(unittest.TestCase):
    def invoke(self, filename, args):
        with patch("sys.argv", [filename, *args]):
            with patch("feature_runner.run_feature") as runner:
                runpy.run_path(str(ROOT / filename), run_name="__main__")
        runner.assert_called_once()
        return runner.call_args.args[2]

    def test_each_feature_builds_its_expected_configuration(self):
        examples = [
            ("inbound_calls.py", ["--mode", "NO"], {"inboundCall": "NO"}),
            ("inbound_calls.py", ["--mode", "MISSED_ONLY"], {"inboundCall": "MISSED_ONLY"}),
            ("inbound_messages.py", ["--enabled", "off"], {"inboundMessage": False}),
            ("outbound_calls.py", ["--enabled", "on"], {"outboundCall": True}),
            ("outbound_messages.py", ["--enabled", "on"], {"outboundMessage": True}),
            ("call_fallback.py", ["--policy", "DROP", "--direction", "outgoing"], {"callFallback": "DROP", "outboundCall": True}),
            ("fallback_recording.py", ["--enabled", "on"], {"callFallback": "CONNECT_TO_DESTINATION", "fallbackRecording": True}),
            ("fallback_recording.py", ["--enabled", "off"], {"fallbackRecording": False}),
            ("drop_message.py", ["--text", "  Goodbye  "], {"callFallback": "DROP", "dropMessage": "Goodbye"}),
            ("reconnect.py", [], {"inboundCall": "NO", "inboundMessage": True, "outboundCall": True}),
        ]
        for filename, args, expected in examples:
            with self.subTest(filename=filename, args=args):
                steps = self.invoke(filename, args)
                self.assertEqual(len(steps), 1)
                actual = steps[0][1].to_frame_data()
                for key, value in expected.items():
                    self.assertEqual(actual[key], value)

    def test_optional_fields_are_omitted_when_requested(self):
        for filename, args, key in [
            ("call_fallback.py", ["--policy", "undeclared"], "callFallback"),
            ("fallback_recording.py", ["--enabled", "undeclared"], "fallbackRecording"),
            ("drop_message.py", ["--omit"], "dropMessage"),
        ]:
            with self.subTest(filename=filename):
                steps = self.invoke(filename, args)
                self.assertNotIn(key, steps[0][1].to_frame_data())

    def test_replacement_and_reset_use_full_defaults(self):
        first, second = self.invoke("replacement.py", [])
        self.assertFalse(first[1].inbound_message)
        self.assertEqual(first[1].drop_message, "Phase one. Goodbye.")
        reset = self.invoke("reset_defaults.py", [])[0][1]
        self.assertEqual(second[1], reset)
        self.assertEqual(reset.to_frame_data(), {
            "inboundCall": "ALL", "outboundCall": False,
            "inboundMessage": True, "outboundMessage": False,
        })

    def test_all_default_previews_never_connect(self):
        for name in (
            "inbound_calls", "inbound_messages", "outbound_calls", "outbound_messages",
            "call_fallback", "fallback_recording", "drop_message", "replacement",
            "reconnect", "reset_defaults",
        ):
            with self.subTest(name=name), patch.dict("os.environ", {}, clear=True):
                with patch("sys.argv", [name]), patch("live.SessionManager") as manager:
                    output = io.StringIO()
                    with contextlib.redirect_stdout(output):
                        runpy.run_path(str(ROOT / f"{name}.py"), run_name="__main__")
                    self.assertIn("Preview only", output.getvalue())
                    manager.assert_not_called()

    def test_invalid_text_exits_before_running(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as result:
            self.invoke("drop_message.py", ["--text", " "])
        self.assertEqual(result.exception.code, 2)
