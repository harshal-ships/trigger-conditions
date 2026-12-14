import asyncio
import contextlib
import io
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

import diagnose_linphone as diagnostic


def result(success=True, code=None):
    return SimpleNamespace(success=success, error_code=code, error_message=None)


class DiagnosticTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.notification = SimpleNamespace(
            call_id="test-call", subscriber_id="p1", session_id="existing-session",
            from_address=SimpleNamespace(value="p2"), to_address=SimpleNamespace(value="p1"),
        )
        self.call = Mock(id="test-call")
        self.call.connect = AsyncMock(return_value=result())
        self.call.disconnect = AsyncMock(return_value=result())
        self.call.close = AsyncMock(return_value=result())
        self.session = Mock(process_call=AsyncMock(return_value=self.call))
        self.sm = Mock(open_session=AsyncMock(return_value=self.session))

    async def test_claims_before_connect_and_releases_agent_without_disconnect_on_success(self):
        async def connect(**kwargs):
            self.session.process_call.assert_awaited_once_with(self.notification)
            return result()

        self.call.connect.side_effect = connect
        with patch.object(diagnostic, "emit") as emit, contextlib.redirect_stdout(io.StringIO()):
            await diagnostic.handle_call(self.sm, self.notification, 30)
        self.sm.open_session.assert_awaited_once_with("existing-session", "p1")
        self.call.connect.assert_awaited_once_with(ring_time_seconds=30)
        self.call.disconnect.assert_not_awaited()
        self.call.close.assert_awaited_once()
        events = {call.args[0]: call.kwargs for call in emit.call_args_list}
        self.assertTrue(events["connect_result"]["success"])
        self.assertEqual(events["incoming_call"]["to_address"], "p1")

    async def test_failed_connect_reports_code_then_ends_test_call(self):
        self.call.connect.return_value = result(False, "CALL_UNANSWERED")
        with patch.object(diagnostic, "emit") as emit, contextlib.redirect_stdout(io.StringIO()):
            await diagnostic.handle_call(self.sm, self.notification, 30)
        events = {call.args[0]: call.kwargs for call in emit.call_args_list}
        self.assertFalse(events["connect_result"]["success"])
        self.assertEqual(events["connect_result"]["error_code"], "CALL_UNANSWERED")
        self.call.disconnect.assert_awaited_once()
        self.call.close.assert_awaited_once()

    async def test_claim_error_is_reported_without_attempting_connect(self):
        self.session.process_call.side_effect = RuntimeError("claim refused")
        with patch.object(diagnostic, "emit") as emit:
            await diagnostic.handle_call(self.sm, self.notification, 30)
        self.call.connect.assert_not_awaited()
        self.assertEqual(emit.call_args.args[0], "diagnostic_error")
        self.assertEqual(emit.call_args.kwargs["stage"], "process_call")

    async def test_remote_termination_does_not_send_redundant_disconnect(self):
        self.call.connect.return_value = result(False, "CALL_TERMINATED")
        with patch.object(diagnostic, "emit") as emit, contextlib.redirect_stdout(io.StringIO()):
            await diagnostic.handle_call(self.sm, self.notification, 30)
        self.call.disconnect.assert_not_awaited()
        self.call.close.assert_awaited_once()
        events = {call.args[0]: call.kwargs for call in emit.call_args_list}
        self.assertEqual(events["connect_result"]["error_code"], "CALL_TERMINATED")

    async def test_closed_call_exception_releases_without_disconnect(self):
        self.call.connect.side_effect = diagnostic.CallClosedError("already ended")
        with patch.object(diagnostic, "emit"):
            await diagnostic.handle_call(self.sm, self.notification, 30)
        self.call.disconnect.assert_not_awaited()
        self.call.close.assert_awaited_once()

    async def test_cancellation_cleans_up_and_stays_cancelled(self):
        self.call.connect.side_effect = asyncio.CancelledError()
        with patch.object(diagnostic, "emit"), self.assertRaises(asyncio.CancelledError):
            await diagnostic.handle_call(self.sm, self.notification, 30)
        self.call.disconnect.assert_awaited_once()
        self.call.close.assert_awaited_once()

    def test_preview_does_not_connect(self):
        with patch("sys.argv", ["diagnose_linphone.py"]), patch.dict("os.environ", {}, clear=True):
            with patch.object(diagnostic, "SessionManager") as manager, contextlib.redirect_stdout(io.StringIO()) as output:
                diagnostic.main()
        manager.assert_not_called()
        self.assertIn("Preview only", output.getvalue())


if __name__ == "__main__":
    unittest.main()
