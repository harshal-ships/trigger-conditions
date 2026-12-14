"""Apply the SDK default trigger settings after testing."""

from agentduet import TriggerConditionsBuilder
from feature_runner import feature_parser, run_feature


def main():
    parser = feature_parser(__doc__)
    parser.set_defaults(seconds=1)
    args = parser.parse_args()
    run_feature(parser, args, [("SDK defaults", TriggerConditionsBuilder().build())],
                "Enables all inbound calls and incoming messages; disables outbound notifications; "
                "leaves fallback, recording, and drop message undeclared. "
                "This is not a restore of the connector's previous custom settings.")


if __name__ == "__main__":
    main()
