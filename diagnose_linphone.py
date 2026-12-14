"""P2 calls P1; explicitly request a connection to P1's configured destination."""

import argparse
import asyncio
from datetime import datetime, timezone
import json
import logging
import os
from time import monotonic

from agentduet import (
    CallClosedError, CallFallback, InboundCallMode, SessionManager, SessionManagerConfig,
    TriggerConditionsBuilder, new_session_id,
)

from cases import require_version


def emit(event, **fields):
    print(json.dumps({"time_utc": datetime.now(timezone.utc).isoformat(),
                      "event": event, **fields}), flush=True)


def result_fields(result):
    return {"success": result.success, "error_code": result.error_code,
            "error_message": result.error_message}


async def handle_call(sm, notification, ring_seconds):
    started = monotonic()
    call = None
    connected = False
    remote_terminated = False
    stage = "open_session"
    emit("incoming_call", call_id=notification.call_id,
         subscriber_id=notification.subscriber_id,
         from_address=notification.from_address.value,
         to_address=notification.to_address.value)
    try:
        session = await sm.open_session(
            notification.session_id or new_session_id(), notification.subscriber_id,
        )
        stage = "process_call"
        call = await session.process_call(notification)
        emit("call_claimed", call_id=call.id)
        stage = "connect"
        emit("connect_requested", call_id=call.id, ring_seconds=ring_seconds)
        result = await call.connect(ring_time_seconds=ring_seconds)
        connected = result.success
        remote_terminated = result.error_code == "CALL_TERMINATED"
        emit("connect_result", call_id=call.id,
             elapsed_seconds=round(monotonic() - started, 3), **result_fields(result))
        if connected:
            print("Server reports connection succeeded. Confirm P1 answered in Linphone "
                  "and P1/P2 can hear each other. Releasing the agent handle now.", flush=True)
        elif remote_terminated:
            print("The server reports termination before confirming connect(). "
                  "If P1/P2 already spoke, record that separately as a command-result discrepancy. "
                  "Releasing the agent handle without requesting another disconnect.", flush=True)
        else:
            print("Connection was not confirmed. Keep connect_result and the call ID for tracing. "
                  "The diagnostic will now end this unsuccessful test call.", flush=True)
    except asyncio.CancelledError:
        emit("diagnostic_cancelled", stage=stage, call_id=notification.call_id)
        raise
    except Exception as error:
        remote_terminated = isinstance(error, CallClosedError)
        emit("diagnostic_error", stage=stage, call_id=notification.call_id,
             error_type=type(error).__name__, error_message=str(error))
    finally:
        if call is not None:
            # A failed/cancelled attempt must not leave a claimed caller waiting.
            if not connected and not remote_terminated:
                try:
                    emit("diagnostic_disconnect_requested", call_id=call.id)
                    result = await call.disconnect()
                    emit("disconnect_result", call_id=call.id, **result_fields(result))
                except Exception as error:
                    emit("cleanup_error", operation="disconnect", call_id=call.id,
                         error_type=type(error).__name__, error_message=str(error))
            try:
                result = await call.close()
                # After successful connect(), close releases only the agent.
                emit("agent_release_result", call_id=call.id, **result_fields(result))
            except Exception as error:
                emit("cleanup_error", operation="close", call_id=call.id,
                     error_type=type(error).__name__, error_message=str(error))


async def run(args, trigger):
    missing = [key for key in ("AGENTDUET_API_KEY", "AGENTDUET_CONNECTOR_UUID") if not os.getenv(key)]
    if missing:
        raise ValueError("Export " + ", ".join(missing))
    config = SessionManagerConfig.create(
        api_key=os.environ["AGENTDUET_API_KEY"],
        connector_uuid=os.environ["AGENTDUET_CONNECTOR_UUID"],
        base_url=os.getenv("AGENTDUET_BASE_URL"),
    )
    async with SessionManager(config) as sm:
        @sm.on_incoming_call
        async def incoming(notification):
            await handle_call(sm, notification, args.ring_seconds)

        await sm.setup_trigger_conditions(trigger)
        emit("setup_applied", mode="ALL", data=trigger.to_frame_data())
        print("READY: call P1 from P2 now. When Linphone rings, answer on P1. "
              "Look for connect_result; setup_applied alone does not confirm ringing.", flush=True)
        try:
            async with asyncio.timeout(args.seconds):
                await sm.run_forever(install_signal_handlers=False)
        except TimeoutError:
            print("Diagnostic window ended. No automatic PASS/FAIL is inferred.", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Apply ALL routing and actively connect incoming test calls")
    parser.add_argument("--seconds", type=int, default=180)
    parser.add_argument("--ring-seconds", type=int, default=30)
    args = parser.parse_args()
    if not 1 <= args.ring_seconds <= 120:
        parser.error("--ring-seconds must be between 1 and 120")
    if args.seconds <= args.ring_seconds:
        parser.error("--seconds must exceed --ring-seconds")
    require_version()
    # DROP ensures any unclaimed call cannot masquerade as our explicit connect.
    trigger = (TriggerConditionsBuilder().inbound_call(InboundCallMode.ALL)
               .call_fallback(CallFallback.DROP).fallback_recording(False).build())
    print("P2 calls P1 -> script claims that call -> script requests connect() -> "
          "check whether P1's Linphone rings -> answer and check two-way audio.\n"
          "This diagnoses active connection under ALL; it does not test MISSED_ONLY.\n"
          "Incoming logs include the call's subscriber/from/to identities so you can verify P1 and P2.\n"
          "After this test, run reset_defaults.py --apply or reapply your intended trigger configuration.", flush=True)
    print(json.dumps(trigger.to_frame_data(), indent=2))
    if not args.apply:
        print("Preview only. Add --apply to connect and handle your incoming test call.")
        return
    logging.basicConfig(level=logging.INFO)
    try:
        asyncio.run(run(args, trigger))
    except KeyboardInterrupt:
        print("Stopped by user. This is not proof of a server-triggered hangup.")
    except Exception as error:
        parser.exit(1, f"{type(error).__name__}: {error}\n")


if __name__ == "__main__":
    main()
