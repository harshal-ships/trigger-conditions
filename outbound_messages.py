"""Test submission of the reserved outbound-message toggle."""

from agentduet import TriggerConditionsBuilder
from feature_runner import feature_parser, run_feature


def main():
    parser = feature_parser(__doc__)
    parser.add_argument("--enabled", choices=["on", "off"], default="on")
    args = parser.parse_args()
    config = TriggerConditionsBuilder().outbound_message(args.enabled == "on").build()
    run_feature(parser, args, [(f"reserved outbound messages: {args.enabled}", config)],
                "This toggle is reserved in 1.2.0b2. Test configuration acceptance only; "
                "Applied confirms the setup request succeeded. No outgoing-message event is expected.")


if __name__ == "__main__":
    main()
