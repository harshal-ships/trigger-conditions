"""Test the six independent combinations of inbound call and message routing."""

from agentduet import InboundCallMode, TriggerConditionsBuilder
from feature_runner import feature_parser, run_feature


def main():
    parser = feature_parser(__doc__)
    parser.add_argument("--calls", choices=[m.value for m in InboundCallMode], default="ALL")
    parser.add_argument("--messages", choices=["on", "off"], default="on")
    args = parser.parse_args()
    config = (TriggerConditionsBuilder().inbound_call(InboundCallMode(args.calls))
              .inbound_message(args.messages == "on").build())
    call_expected = {
        "ALL": "incoming_call is expected for an incoming call",
        "MISSED_ONLY": "incoming_call is expected only after every other destination misses; an answered call must not notify",
        "NO": "no incoming_call event is expected",
    }[args.calls]
    message_expected = "an incoming_message event" if args.messages == "on" else "no incoming_message event"
    run_feature(parser, args, [(f"calls={args.calls}, messages={args.messages}", config)],
                f"After Applied, place a test call and separately send a fresh message. Calls: {call_expected}. "
                f"Messages: expect {message_expected}. Repeat on each configured message channel. "
                "These are notification checks; calls are left unclaimed. Establish enabled positive controls first.")


if __name__ == "__main__":
    main()
