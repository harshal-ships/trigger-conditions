"""Test delivery of all, missed-only, or no incoming calls."""

from agentduet import InboundCallMode, TriggerConditionsBuilder
from feature_runner import feature_parser, run_feature


def main():
    parser = feature_parser(__doc__)
    parser.add_argument("--mode", choices=[m.value for m in InboundCallMode], default="ALL")
    args = parser.parse_args()
    config = TriggerConditionsBuilder().inbound_call(InboundCallMode(args.mode)).build()
    expected = {
        "ALL": "Call the subscriber: expect an incoming_call event.",
        "MISSED_ONLY": "Answered elsewhere: no event. Nobody answers: expect incoming_call, then hangup because this observer does not claim it. For separate guided runs use missed_only_answered.py and missed_only_unclaimed.py.",
        "NO": "Call the subscriber: expect no incoming_call event. Establish an ALL positive control first.",
    }
    run_feature(parser, args, [(f"inbound calls: {args.mode}", config)],
                expected[args.mode] + " Calls are left unclaimed; fallback still applies.")


if __name__ == "__main__":
    main()
