"""Preview or apply one trigger case, then observe notifications without claiming calls."""

import argparse
import asyncio
from collections import Counter
import json
import logging
import os

from agentduet import SessionManager, SessionManagerConfig, TriggerConditions

from cases import CASES, require_version


def resolve(name):
    return TriggerConditions() if name == "defaults" else CASES[name].build()


async def observe(sm, name, seconds, config=None):
    config = resolve(name) if config is None else config
    await sm.setup_trigger_conditions(config)
    print(f"Applied {name}; observing for {seconds}s. Generate the test traffic now.", flush=True)
    try:
        await asyncio.wait_for(sm.run_forever(install_signal_handlers=False), timeout=seconds)
    except TimeoutError:
        pass


async def run(args, steps=None):
    missing = [key for key in ("AGENTDUET_API_KEY", "AGENTDUET_CONNECTOR_UUID") if not os.getenv(key)]
    if missing:
        raise ValueError("Export these environment variables first: " + ", ".join(missing))
    config = SessionManagerConfig.create(
        api_key=os.environ["AGENTDUET_API_KEY"],
        connector_uuid=os.environ["AGENTDUET_CONNECTOR_UUID"],
        base_url=os.getenv("AGENTDUET_BASE_URL"),
    )
    counts = Counter()

    def record(kind, event):
        counts[kind] += 1
        # No message bodies, addresses, credentials, or recording audio in logs.
        print(json.dumps({
            "event": kind,
            "id": getattr(event, "call_id", None) or getattr(event, "recording_id", None),
            "count": counts[kind],
        }), flush=True)

    async with SessionManager(config) as sm:
        @sm.on_incoming_call
        async def incoming_call(event):
            record("incoming_call", event)

        @sm.on_outgoing_call
        async def outgoing_call(event):
            record("outgoing_call", event)

        @sm.on_incoming_message
        async def incoming_message(event):
            record("incoming_message", event)

        @sm.on_call_recording(auto_ack=False)
        async def recording(event):
            record("recording", event)

        try:
            selected = steps if steps is not None else [
                (name, resolve(name))
                for name in [args.case] + ([args.then_case] if args.then_case else [])
            ]
            for name, trigger_config in selected:
                counts.clear()
                await observe(sm, name, args.seconds, trigger_config)
                print(json.dumps({"case": name, "observed": dict(counts)}), flush=True)
        finally:
            if args.restore_defaults:
                await sm.setup_trigger_conditions(TriggerConditions())
                print("Applied SDK defaults (not the connector's previous configuration).", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--list", action="store_true", help="List all 288 cases as JSON lines")
    parser.add_argument("--case", choices=["defaults", *CASES], default="defaults")
    parser.add_argument("--then-case", choices=["defaults", *CASES], help="Apply another complete config on the same connection")
    parser.add_argument("--seconds", type=int, default=60, help="Observation window per case")
    parser.add_argument("--apply", action="store_true", help="Connect and replace server routing; otherwise preview only")
    parser.add_argument("--restore-defaults", action="store_true", help="Apply SDK defaults on exit; cannot recover previous server config")
    args = parser.parse_args()
    if args.seconds < 1:
        parser.error("--seconds must be positive")
    require_version()
    if args.list:
        for case in CASES.values():
            print(json.dumps({"case": case.id, "data": case.expected_frame()}))
        return
    for name in [args.case] + ([args.then_case] if args.then_case else []):
        print(json.dumps({"case": name, "data": resolve(name).to_frame_data()}, indent=2))
    if not args.apply:
        print("Preview only. Add --apply to replace connector routing and observe events.")
        return
    logging.basicConfig(level=logging.INFO)
    try:
        asyncio.run(run(args))
    except KeyboardInterrupt:
        print("Stopped.")
    except Exception as error:
        parser.exit(1, f"{type(error).__name__}: {error}\n")


if __name__ == "__main__":
    main()
