"""MISSED_ONLY: another destination answers, so this connector should not be notified."""

from agentduet import InboundCallMode, TriggerConditionsBuilder
from feature_runner import feature_parser, run_feature


def main():
    parser = feature_parser(__doc__)
    parser.set_defaults(seconds=180)
    args = parser.parse_args()
    config = TriggerConditionsBuilder().inbound_call(InboundCallMode.MISSED_ONLY).build()
    run_feature(parser, args, [("MISSED_ONLY: answered elsewhere", config)],
                "1. Wait for Applied. 2. Call the subscriber from another phone. "
                "3. ANSWER at the subscriber's other configured destination and confirm audio. "
                "4. Hang up. EXPECT: no incoming_call event for that call. "
                "This checks notification filtering; it does not exercise unclaimed-call fallback. "
                "If no other destination can answer, mark this scenario BLOCKED, not passed. "
                "First confirm an ALL positive control delivers notifications for this subscriber.")


if __name__ == "__main__":
    main()
