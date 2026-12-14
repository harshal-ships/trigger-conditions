"""Test absolute replacement of configuration on one connection."""

from agentduet import CallFallback, TriggerConditionsBuilder
from feature_runner import feature_parser, run_feature


def main():
    parser = feature_parser(__doc__)
    args = parser.parse_args()
    first = (TriggerConditionsBuilder().inbound_message(False)
             .call_fallback(CallFallback.DROP).drop_message("Phase one. Goodbye.").build())
    second = TriggerConditionsBuilder().build()
    run_feature(parser, args, [
        ("1: messages disabled, DROP with announcement", first),
        ("2: SDK defaults, messages enabled, fallback undeclared", second),
    ], "Two phases, each lasting --seconds. In phase 1, send a message (no event) and call "
       "(announcement then hangup). Wait for Applied 2, then use fresh traffic: message "
       "event should arrive; an unclaimed incoming call should connect to its destination "
       "without the old announcement. Finish phase-1 calls before phase 2.")


if __name__ == "__main__":
    main()
