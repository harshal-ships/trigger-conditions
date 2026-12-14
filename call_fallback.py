"""Test what happens when this observer leaves a call unclaimed."""

from agentduet import CallFallback, InboundCallMode, TriggerConditionsBuilder
from feature_runner import feature_parser, run_feature


def main():
    parser = feature_parser(__doc__)
    parser.add_argument("--policy", choices=["undeclared", *[p.value for p in CallFallback]], default="CONNECT_TO_DESTINATION")
    parser.add_argument("--mode", choices=[m.value for m in InboundCallMode], default="ALL")
    parser.add_argument("--direction", choices=["incoming", "outgoing"], default="incoming")
    args = parser.parse_args()
    builder = (TriggerConditionsBuilder().inbound_call(InboundCallMode(args.mode))
               .outbound_call(args.direction == "outgoing"))
    if args.policy != "undeclared":
        builder.call_fallback(CallFallback(args.policy))
    connects = args.policy != "DROP" and (args.direction == "outgoing" or args.mode == "ALL")
    action = "Call the subscriber" if args.direction == "incoming" else "Dial from the subscriber's own line"
    expected = "connect to the destination without the agent" if connects else "hang up"
    run_feature(parser, args, [(f"fallback: {args.direction}/{args.mode}/{args.policy}", builder.build())],
                f"{action}. Leave the call unclaimed beyond its 10-second claim window. "
                f"If the call reaches fallback, expect it to {expected}. Verify on the phones, not just in event logs.")


if __name__ == "__main__":
    main()
