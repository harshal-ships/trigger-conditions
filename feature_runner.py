"""Shared connection/logging support for the individual feature scripts."""

import argparse
import asyncio
import json
import logging

from cases import require_version
from live import run


def feature_parser(description):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--seconds", type=int, default=90, help="Seconds to observe each phase (default: 90)")
    parser.add_argument("--apply", action="store_true", help="Apply routing and connect; omitted means preview only")
    parser.add_argument("--restore-defaults", action="store_true", help="Apply SDK defaults on exit, not the previous configuration")
    return parser


def run_feature(parser, args, steps, instructions):
    if args.seconds < 1:
        parser.error("--seconds must be positive")
    require_version()
    print(instructions, flush=True)
    for name, config in steps:
        print(json.dumps({"phase": name, "data": config.to_frame_data()}, indent=2), flush=True)
    if not args.apply:
        print("Preview only. Add --apply to run this feature against the connector.")
        return
    logging.basicConfig(level=logging.INFO)
    try:
        asyncio.run(run(args, steps=steps))
    except KeyboardInterrupt:
        print("Stopped.")
    except Exception as error:
        parser.exit(1, f"{type(error).__name__}: {error}\n")
