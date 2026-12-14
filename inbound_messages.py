"""Test incoming WhatsApp/DDUET message delivery."""

from agentduet import TriggerConditionsBuilder
from feature_runner import feature_parser, run_feature


def main():
    parser = feature_parser(__doc__)
    parser.add_argument("--enabled", choices=["on", "off"], default="on")
    args = parser.parse_args()
    config = TriggerConditionsBuilder().inbound_message(args.enabled == "on").build()
    expected = "Expect incoming_message events." if args.enabled == "on" else "Expect no incoming_message events; verify the same sender with on first."
    run_feature(parser, args, [(f"inbound messages: {args.enabled}", config)],
                "After Applied, send a message from another account on each configured channel. " + expected)


if __name__ == "__main__":
    main()
