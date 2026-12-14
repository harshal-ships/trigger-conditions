"""Exercise every feature entry point without network access."""

import contextlib
import io
from itertools import product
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
            "missed_only_answered", "missed_only_unclaimed", "routing_combinations",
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

    def test_missed_only_scenarios_keep_mode_and_select_each_policy(self):
        answered = self.invoke("missed_only_answered.py", [])[0][1].to_frame_data()
        self.assertEqual(answered["inboundCall"], "MISSED_ONLY")
        self.assertNotIn("callFallback", answered)
        for policy in ("undeclared", "DROP", "CONNECT_TO_DESTINATION"):
            with self.subTest(policy=policy):
                config = self.invoke("missed_only_unclaimed.py", ["--policy", policy])[0][1].to_frame_data()
                self.assertEqual(config["inboundCall"], "MISSED_ONLY")
                if policy == "undeclared":
                    self.assertNotIn("callFallback", config)
                else:
                    self.assertEqual(config["callFallback"], policy)

    def test_all_six_inbound_routing_pairs(self):
        for mode, messages in product(("ALL", "MISSED_ONLY", "NO"), ("on", "off")):
            with self.subTest(mode=mode, messages=messages):
                config = self.invoke("routing_combinations.py", ["--calls", mode, "--messages", messages])[0][1]
                self.assertEqual(config.inbound_call.value, mode)
                self.assertIs(config.inbound_message, messages == "on")

    def test_recording_all_54_variants(self):
        for mode, policy, direction, recording in product(
            ("ALL", "MISSED_ONLY", "NO"), ("undeclared", "DROP", "CONNECT_TO_DESTINATION"),
            ("incoming", "outgoing"), ("undeclared", "on", "off"),
        ):
            with self.subTest(mode=mode, policy=policy, direction=direction, recording=recording):
                args = ["--mode", mode, "--policy", policy, "--direction", direction, "--enabled", recording]
                config = self.invoke("fallback_recording.py", args)[0][1].to_frame_data()
                self.assertEqual(config["inboundCall"], mode)
                self.assertIs(config["outboundCall"], direction == "outgoing")
                if policy == "undeclared":
                    self.assertNotIn("callFallback", config)
                else:
                    self.assertEqual(config["callFallback"], policy)
                if recording == "undeclared":
                    self.assertNotIn("fallbackRecording", config)
                else:
                    self.assertIs(config["fallbackRecording"], recording == "on")

    def test_drop_text_valid_and_invalid_policy_mode_direction_combinations(self):
        for mode, policy, direction, omit in product(
            ("ALL", "MISSED_ONLY", "NO"), ("undeclared", "DROP", "CONNECT_TO_DESTINATION"),
            ("incoming", "outgoing"), (False, True),
        ):
            with self.subTest(mode=mode, policy=policy, direction=direction, omit=omit):
                args = ["--mode", mode, "--policy", policy, "--direction", direction, "--text", "Goodbye"]
                if omit:
                    args.append("--omit")
                if not omit and policy != "DROP":
                    with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as result:
                        self.invoke("drop_message.py", args)
                    self.assertEqual(result.exception.code, 2)
                    continue
                config = self.invoke("drop_message.py", args)[0][1].to_frame_data()
                self.assertEqual(config["inboundCall"], mode)
                self.assertIs(config["outboundCall"], direction == "outgoing")
                self.assertEqual(config.get("callFallback"), None if policy == "undeclared" else policy)
                self.assertEqual(config.get("dropMessage"), None if omit else "Goodbye")

    def test_dropped_recording_case_does_not_promise_a_recording(self):
        for args in (["--enabled", "on", "--policy", "DROP"], ["--enabled", "on", "--mode", "MISSED_ONLY"]):
            with self.subTest(args=args), patch("sys.argv", ["fallback_recording.py", *args]):
                with patch("feature_runner.run_feature") as runner:
                    runpy.run_path(str(ROOT / "fallback_recording.py"), run_name="__main__")
                self.assertIn("no fallback recording for this dropped call", runner.call_args.args[3])
