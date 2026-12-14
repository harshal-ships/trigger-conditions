"""MISSED_ONLY: nobody answers; observe notification, then unclaimed-call fallback."""

from agentduet import CallFallback, InboundCallMode, TriggerConditionsBuilder
from feature_runner import feature_parser, run_feature


def main():
    parser = feature_parser(__doc__)
    parser.set_defaults(seconds=180)
    parser.add_argument("--policy", choices=["undeclared", *[p.value for p in CallFallback]], default="undeclared")
    args = parser.parse_args()
    builder = TriggerConditionsBuilder().inbound_call(InboundCallMode.MISSED_ONLY)
    if args.policy != "undeclared":
        builder.call_fallback(CallFallback(args.policy))
    run_feature(parser, args, [(f"MISSED_ONLY: nobody answers; fallback={args.policy}", builder.build())],
                "1. Wait for Applied. 2. Call the subscriber from another phone. "
                "3. DO NOT answer at any other destination; wait through their full ring timeout. "
                "4. Keep the caller on the line. EXPECT first: an incoming_call event. "
                "This observer never claims the call. EXPECT next: hangup after its 10-second claim window. "
                "The claim window starts at notification, not when you dial. "
                "All three fallback policies drop an unclaimed incoming MISSED_ONLY call, "
                "including CONNECT_TO_DESTINATION. No custom drop announcement is configured.")


if __name__ == "__main__":
    main()
