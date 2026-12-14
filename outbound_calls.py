"""Test notifications when the subscriber calls from its own line."""

from agentduet import TriggerConditionsBuilder
from feature_runner import feature_parser, run_feature


def main():
    parser = feature_parser(__doc__)
    parser.add_argument("--enabled", choices=["on", "off"], default="on")
    args = parser.parse_args()
    config = TriggerConditionsBuilder().outbound_call(args.enabled == "on").build()
    expected = "Expect outgoing_call." if args.enabled == "on" else "Expect no outgoing_call; establish an on positive control first."
    run_feature(parser, args, [(f"subscriber outgoing calls: {args.enabled}", config)],
                "After Applied, dial from the subscriber's own phone/line outside the SDK. " + expected
                + " The observer leaves the call unclaimed.")


if __name__ == "__main__":
    main()
