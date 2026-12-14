"""Test an announcement before explicit DROP fallback hangs up."""

from agentduet import CallFallback, InboundCallMode, TriggerConditionsBuilder
from feature_runner import feature_parser, run_feature


def main():
    parser = feature_parser(__doc__)
    parser.add_argument("--text", default="No agent is available. Goodbye.")
    parser.add_argument("--omit", action="store_true", help="Compare with a silent DROP (no announcement configured)")
    parser.add_argument("--mode", choices=[m.value for m in InboundCallMode], default="ALL")
    parser.add_argument("--direction", choices=["incoming", "outgoing"], default="incoming")
    parser.add_argument("--policy", choices=["undeclared", *[p.value for p in CallFallback]], default="DROP",
                        help="Text requires DROP; other policies require --omit or fail local validation")
    args = parser.parse_args()
    builder = (TriggerConditionsBuilder().inbound_call(InboundCallMode(args.mode))
               .outbound_call(args.direction == "outgoing"))
    if args.policy != "undeclared":
        builder.call_fallback(CallFallback(args.policy))
    if not args.omit:
        builder.drop_message(args.text)
    try:
        config = builder.build()
    except ValueError as error:
        parser.error(str(error))
    connects = args.policy != "DROP" and (args.direction == "outgoing" or args.mode == "ALL")
    if connects:
        expected = "connection to the destination without a custom announcement"
    elif args.policy == "DROP" and not args.omit:
        expected = "the configured announcement followed by hangup when explicit DROP fallback runs"
    else:
        expected = "silent hangup"
    action = "Call the subscriber" if args.direction == "incoming" else "Dial from the subscriber's own line"
    precondition = ""
    if args.direction == "incoming" and args.mode == "MISSED_ONLY":
        precondition = "Let every other destination miss before waiting for the connector notification. "
    if args.direction == "incoming" and args.mode == "NO":
        precondition = ("No incoming_call notification should arrive. A call dropped by inbound routing "
                        "before explicit DROP fallback runs is silent; an announcement requires that explicit fallback path. ")
    run_feature(parser, args, [(f"drop message: {args.direction}/{args.mode}/{args.policy}, omitted={args.omit}", config)],
                f"{action}. {precondition}Leave the call unclaimed and keep listening. If fallback runs, expect {expected}.")


if __name__ == "__main__":
    main()
