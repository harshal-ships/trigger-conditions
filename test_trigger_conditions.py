"""Offline contract tests; only the transport/model runner is mocked."""

import asyncio
from dataclasses import FrozenInstanceError
import unittest
from unittest.mock import AsyncMock, Mock, patch

from agentduet import (
    CallFallback, InboundCallMode, SessionManager, TriggerConditions,
    TriggerConditionsBuilder, VoiceAgent,
)
from agentduet.exceptions import (
    AgentDuetError, ForbiddenError, InvalidRequestError,
    RequestTimeoutError, TransportError,
)
from agentduet.models import ResponseFrame

from cases import CASES, require_version


def setUpModule():
    require_version()


DEFAULT_FRAME = {
    "inboundCall": "ALL", "outboundCall": False,
    "inboundMessage": True, "outboundMessage": False,
}


class ConfigurationTests(unittest.TestCase):
    def test_matrix_has_288_distinct_configurations(self):
        self.assertEqual(len(CASES), 288)
        frames = {tuple(case.expected_frame().items()) for case in CASES.values()}
        self.assertEqual(len(frames), 288)

    def test_defaults_and_optional_fields_omitted(self):
        self.assertEqual(TriggerConditions().to_frame_data(), DEFAULT_FRAME)
        self.assertEqual(TriggerConditionsBuilder().build(), TriggerConditions())

    def test_builder_chaining_and_last_write_wins(self):
        builder = TriggerConditionsBuilder()
        values = {
            "inbound_call": (InboundCallMode.NO, InboundCallMode.ALL),
            "outbound_call": (True, False), "inbound_message": (False, True),
            "outbound_message": (True, False),
            "call_fallback": (CallFallback.DROP, None),
            "fallback_recording": (True, None), "drop_message": ("Goodbye", None),
        }
        for field, pair in values.items():
            for value in pair:
                self.assertIs(getattr(builder, field)(value), builder)
        self.assertEqual(builder.build(), TriggerConditions())

    def test_built_config_is_immutable_and_independent(self):
        builder = TriggerConditionsBuilder()
        first = builder.build()
        second = builder.inbound_call(InboundCallMode.NO).build()
        self.assertEqual(first.inbound_call, InboundCallMode.ALL)
        self.assertEqual(second.inbound_call, InboundCallMode.NO)
        with self.assertRaises(FrozenInstanceError):
            first.inbound_message = False
        frame = first.to_frame_data()
        frame["inboundCall"] = "NO"
        self.assertEqual(first.to_frame_data(), DEFAULT_FRAME)

    def test_invalid_enums_and_recording_rejected_by_both_entry_points(self):
        invalid = {
            "inbound_call": (None, "ALL", "NO", "bad", 1, True),
            "call_fallback": ("DROP", "CONNECT_TO_DESTINATION", "bad", 1, False),
            "fallback_recording": (0, 1, "true", "false", [], {}),
        }
        for field, values in invalid.items():
            for value in values:
                with self.subTest(field=field, value=value):
                    with self.assertRaises(ValueError):
                        TriggerConditions(**{field: value})
                    with self.assertRaises(ValueError):
                        getattr(TriggerConditionsBuilder(), field)(value).build()

    def test_invalid_drop_messages(self):
        for value in ("", " ", "\t\n", "x" * 501, 1, True, [], {}):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    TriggerConditions(call_fallback=CallFallback.DROP, drop_message=value)
                with self.assertRaises(ValueError):
                    (TriggerConditionsBuilder().call_fallback(CallFallback.DROP)
                     .drop_message(value).build())

    def test_drop_message_boundaries_trim_and_unicode(self):
        for value, expected in (
            ("x", "x"), ("x" * 500, "x" * 500),
            (" \n Goodbye \t", "Goodbye"),
            (" " + "x" * 500 + " ", "x" * 500), ("नमस्ते 👋", "नमस्ते 👋"),
        ):
            with self.subTest(length=len(value)):
                config = TriggerConditions(call_fallback=CallFallback.DROP, drop_message=value)
                built = (TriggerConditionsBuilder().drop_message(value)
                         .call_fallback(CallFallback.DROP).build())
                self.assertEqual(config, built)
                self.assertEqual(config.drop_message, expected)
                self.assertEqual(config.to_frame_data()["dropMessage"], expected)

    def test_drop_message_requires_explicit_drop(self):
        for fallback in (None, CallFallback.CONNECT_TO_DESTINATION):
            with self.subTest(fallback=fallback):
                with self.assertRaises(ValueError):
                    TriggerConditions(call_fallback=fallback, drop_message="Goodbye")
                with self.assertRaises(ValueError):
                    (TriggerConditionsBuilder().drop_message("Goodbye")
                     .call_fallback(fallback).build())

    def test_legacy_call_log_is_absent(self):
        self.assertFalse(hasattr(TriggerConditionsBuilder(), "call_log"))
        self.assertFalse(hasattr(TriggerConditions(), "call_log"))

    def test_routing_bool_validation_gap_in_this_version(self):
        # Characterization, NOT desired validation: b2 passes non-bools through.
        for field in ("outbound_call", "inbound_message", "outbound_message"):
            for value in (None, 1, "false"):
                with self.subTest(field=field, value=value):
                    config = getattr(TriggerConditionsBuilder(), field)(value).build()
                    self.assertEqual(getattr(config, field), value)


class SetupTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        # Exercise the real setup/connected-check code without constructing HTTP clients.
        self.sm = SessionManager.__new__(SessionManager)
        self.sm._connected = True
        self.sm._closed = False
        self.sm._sm_connection = Mock()
        self.sm._sm_connection.is_connected.return_value = True
        self.request = AsyncMock(return_value=ResponseFrame(True, None, None, None))
        self.sm._sm_connection.request = self.request

    async def test_disconnected_closed_and_transport_down(self):
        for connected, closed, transport in ((False, False, False), (True, True, True), (True, False, False)):
            with self.subTest(state=(connected, closed, transport)):
                self.sm._connected, self.sm._closed = connected, closed
                self.sm._sm_connection.is_connected.return_value = transport
                with self.assertRaises(TransportError):
                    await self.sm.setup_trigger_conditions(TriggerConditions())
                self.request.assert_not_awaited()

    async def test_server_rejections_propagate(self):
        for code, error in (("INVALID_REQUEST", InvalidRequestError), ("FORBIDDEN", ForbiddenError), ("UNKNOWN", AgentDuetError)):
            with self.subTest(code=code):
                self.request.return_value = ResponseFrame(False, None, code, "test rejection")
                with self.assertRaises(error):
                    await self.sm.setup_trigger_conditions(TriggerConditions())

    async def test_transport_timeout_and_cancellation_propagate_without_retry(self):
        for error in (TransportError("offline"), RequestTimeoutError("timeout"), asyncio.CancelledError()):
            with self.subTest(error=type(error).__name__):
                self.request.reset_mock()
                self.request.side_effect = error
                with self.assertRaises(type(error)):
                    await self.sm.setup_trigger_conditions(TriggerConditions())
                self.request.assert_awaited_once()

    async def test_replacement_sends_complete_defaults_and_omits_previous_options(self):
        previous = TriggerConditions(
            inbound_call=InboundCallMode.NO, outbound_call=True,
            inbound_message=False, outbound_message=True,
            call_fallback=CallFallback.DROP, fallback_recording=True, drop_message="Goodbye",
        )
        await self.sm.setup_trigger_conditions(previous)
        await self.sm.setup_trigger_conditions(TriggerConditions())
        self.assertEqual(self.request.await_count, 2)
        self.assertEqual(self.request.await_args.args[0], {
            "type": "trigger_conditions.setup", "data": DEFAULT_FRAME,
        })

    async def test_reconnect_does_not_resend_trigger_configuration(self):
        self.sm._sm_connection.id = "offline-test"
        self.sm._recordings = Mock()
        self.sm.schedule = Mock()
        self.sm.schedule._resync = AsyncMock()
        await self.sm.setup_trigger_conditions(TriggerConditions())
        self.request.reset_mock()
        await self.sm._on_reconnected()
        self.request.assert_not_awaited()


def matrix_test(case):
    async def test(self):
        config = case.build()
        expected = case.expected_frame()
        self.assertEqual(config.to_frame_data(), expected)
        direct = TriggerConditions(
            inbound_call=case.mode, outbound_call=case.outbound_call,
            inbound_message=case.inbound_message, outbound_message=case.outbound_message,
            call_fallback=case.fallback, fallback_recording=case.recording,
            drop_message="No agent is available. Goodbye." if case.announcement else None,
        )
        self.assertEqual(config, direct)
        result = await self.sm.setup_trigger_conditions(config)
        self.assertIsNone(result)
        self.request.assert_awaited_once_with({"type": "trigger_conditions.setup", "data": expected})
    return test


for case_id, case in CASES.items():
    setattr(SetupTests, f"test_matrix_{case_id}", matrix_test(case))


class VoiceAgentTests(unittest.IsolatedAsyncioTestCase):
    async def test_startup_modes_and_none(self):
        for mode in (None, *InboundCallMode):
            with self.subTest(mode=mode):
                sm = Mock()
                sm.setup_trigger_conditions = AsyncMock()
                sm.run_forever = AsyncMock()
                context = AsyncMock()
                context.__aenter__.return_value = sm
                with patch("agentduet.voice_agent.SessionManager", return_value=context):
                    await VoiceAgent(Mock(), inbound=mode).serve(Mock())
                if mode is None:
                    sm.setup_trigger_conditions.assert_not_awaited()
                else:
                    sm.setup_trigger_conditions.assert_awaited_once()
                    config = sm.setup_trigger_conditions.await_args.args[0]
                    self.assertEqual(config.to_frame_data(), {**DEFAULT_FRAME, "inboundCall": mode.value})

    async def test_setup_failure_is_logged_and_serving_continues(self):
        sm = Mock()
        sm.setup_trigger_conditions = AsyncMock(side_effect=TransportError("test"))
        sm.run_forever = AsyncMock()
        context = AsyncMock()
        context.__aenter__.return_value = sm
        with patch("agentduet.voice_agent.SessionManager", return_value=context):
            with self.assertLogs("agentduet.voice_agent", level="WARNING"):
                await VoiceAgent(Mock()).serve(Mock())
        sm.run_forever.assert_awaited_once()


if __name__ == "__main__":
    unittest.main()
