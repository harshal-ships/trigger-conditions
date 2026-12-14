"""Test recording for calls connected by fallback without an agent."""

from agentduet import CallFallback, InboundCallMode, TriggerConditionsBuilder
from feature_runner import feature_parser, run_feature


def main():
    parser = feature_parser(__doc__)
    parser.add_argument("--enabled", choices=["on", "off", "undeclared"], default="off")
    parser.add_argument("--direction", choices=["incoming", "outgoing"], default="incoming")
    parser.add_argument("--mode", choices=[m.value for m in InboundCallMode], default="ALL")
    parser.add_argument("--policy", choices=["undeclared", *[p.value for p in CallFallback]], default="CONNECT_TO_DESTINATION")
    args = parser.parse_args()
    builder = (TriggerConditionsBuilder().inbound_call(InboundCallMode(args.mode))
               .outbound_call(args.direction == "outgoing"))
    if args.policy != "undeclared":
        builder.call_fallback(CallFallback(args.policy))
    if args.enabled != "undeclared":
        builder.fallback_recording(args.enabled == "on")
    action = "Call the subscriber" if args.direction == "incoming" else "Dial from the subscriber's own line"
    connects = args.policy != "DROP" and (args.direction == "outgoing" or args.mode == "ALL")
    if connects:
        procedure = "Let fallback connect to the destination, speak, then hang up."
        expected = ("With participants' recording consent, expect a new recording after hangup; the server gives no recording announcement."
                    if args.enabled == "on" else "Expect no new recording for this call.")
    else:
        procedure = "Leave the call unclaimed. If it reaches fallback, expect hangup, not connection."
        expected = "Expect no fallback recording for this dropped call, even when recording is on."
    if args.direction == "incoming" and args.mode == "MISSED_ONLY":
        procedure = "Let every other destination miss first. " + procedure
    if args.direction == "incoming" and args.mode == "NO":
        procedure = "No incoming_call event should be delivered. " + procedure
    run_feature(parser, args, [(f"recording={args.enabled}, {args.direction}/{args.mode}/{args.policy}", builder.build())],
                f"{action}. {procedure} {expected} "
                "Pending older recordings may also appear. Recording events are not downloaded or acknowledged/deleted.")


if __name__ == "__main__":
    main()
