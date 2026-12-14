"""Test recording for calls connected by fallback without an agent."""

from agentduet import CallFallback, TriggerConditionsBuilder
from feature_runner import feature_parser, run_feature


def main():
    parser = feature_parser(__doc__)
    parser.add_argument("--enabled", choices=["on", "off", "undeclared"], default="off")
    parser.add_argument("--direction", choices=["incoming", "outgoing"], default="incoming")
    args = parser.parse_args()
    builder = (TriggerConditionsBuilder().call_fallback(CallFallback.CONNECT_TO_DESTINATION)
               .outbound_call(args.direction == "outgoing"))
    if args.enabled != "undeclared":
        builder.fallback_recording(args.enabled == "on")
    action = "Call the subscriber" if args.direction == "incoming" else "Dial from the subscriber's own line"
    expected = ("With participants' recording consent, expect a new recording after hangup; the server gives no recording announcement."
                if args.enabled == "on" else "Expect no new recording for this call.")
    run_feature(parser, args, [(f"fallback recording: {args.enabled}", builder.build())],
                f"{action}, let fallback connect to the destination, speak, then hang up. {expected} "
                "Pending older recordings may also appear. Recording events are not downloaded or acknowledged/deleted.")


if __name__ == "__main__":
    main()
