"""Check preview isolation and live-runner cleanup with no external traffic."""

import argparse
import asyncio
import contextlib
import io
import json
import unittest
from unittest.mock import AsyncMock, Mock, patch

from agentduet import TriggerConditions
from agentduet.exceptions import TransportError

import live
from cases import require_version


def setUpModule():
    require_version()


class PreviewTests(unittest.TestCase):
    def test_preview_needs_no_credentials_and_never_connects(self):
        output = io.StringIO()
        with patch.dict("os.environ", {}, clear=True), patch("sys.argv", ["live.py"]):
            with patch.object(live, "SessionManager") as manager, contextlib.redirect_stdout(output):
                live.main()
        manager.assert_not_called()
        self.assertIn("Preview only", output.getvalue())

    def test_list_exposes_all_cases_without_connecting(self):
        output = io.StringIO()
        with patch("sys.argv", ["live.py", "--list"]):
            with patch.object(live, "SessionManager") as manager, contextlib.redirect_stdout(output):
                live.main()
        manager.assert_not_called()
        rows = [json.loads(row) for row in output.getvalue().splitlines()]
        self.assertEqual(len(rows), 288)
        self.assertEqual(len({row["case"] for row in rows}), 288)


class LiveRunnerTests(unittest.IsolatedAsyncioTestCase):
    async def test_setup_rejection_does_not_start_observation(self):
        sm = Mock()
        sm.setup_trigger_conditions = AsyncMock(side_effect=TransportError("test rejection"))
        sm.run_forever = AsyncMock()
        with self.assertRaises(TransportError):
            await live.observe(sm, "defaults", 1)
        sm.run_forever.assert_not_awaited()

    async def test_observation_timeout_cancels_waiter(self):
        sm = Mock()
        sm.setup_trigger_conditions = AsyncMock()
        stopped = asyncio.Event()

        async def wait(**kwargs):
            sm.setup_trigger_conditions.assert_awaited_once()
            try:
                await asyncio.Event().wait()
            finally:
                stopped.set()

        sm.run_forever = AsyncMock(side_effect=wait)
        with contextlib.redirect_stdout(io.StringIO()):
            await live.observe(sm, "defaults", 0.01)
        self.assertTrue(stopped.is_set())
        sm.run_forever.assert_awaited_once_with(install_signal_handlers=False)

    async def test_missing_credentials_fail_before_connection(self):
        with patch.dict("os.environ", {}, clear=True), patch.object(live, "SessionManager") as manager:
            with self.assertRaisesRegex(ValueError, "AGENTDUET_API_KEY"):
                await live.run(argparse.Namespace())
            manager.assert_not_called()

    async def test_requested_defaults_restored_after_observation_failure(self):
        args = argparse.Namespace(case="TC001", then_case=None, seconds=1, restore_defaults=True)
        sm = Mock()
        sm.setup_trigger_conditions = AsyncMock()
        context = AsyncMock()
        context.__aenter__.return_value = sm
        with patch.dict("os.environ", {"AGENTDUET_API_KEY": "test", "AGENTDUET_CONNECTOR_UUID": "test"}):
            with patch.object(live, "SessionManagerConfig"), patch.object(live, "SessionManager", return_value=context):
                with patch.object(live, "observe", side_effect=TransportError("test")):
                    with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(TransportError):
                        await live.run(args)
        sm.setup_trigger_conditions.assert_awaited_once_with(TriggerConditions())
        sm.on_call_recording.assert_called_once_with(auto_ack=False)
        context.__aexit__.assert_awaited_once()
