"""Observe whether trigger routing persists across automatic reconnect."""

from agentduet import InboundCallMode, TriggerConditionsBuilder
from feature_runner import feature_parser, run_feature


def main():
    parser = feature_parser(__doc__)
    parser.set_defaults(seconds=180)
    args = parser.parse_args()
    config = (TriggerConditionsBuilder().inbound_call(InboundCallMode.NO)
              .inbound_message(True).outbound_call(True).build())
    run_feature(parser, args, [("reconnect: inbound calls disabled, messages/outgoing calls enabled", config)],
                "First send a message and place a subscriber-originated outgoing call: expect events. "
                "An incoming call should not notify. Temporarily interrupt this machine's network, "
                "restore it, and wait for SDK reconnect logs without restarting the script. "
                "Repeat fresh traffic: the same routing should hold. Setup is sent only once by this script.")


if __name__ == "__main__":
    main()
