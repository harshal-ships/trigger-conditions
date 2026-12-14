"""Test an announcement before explicit DROP fallback hangs up."""

from agentduet import CallFallback, TriggerConditionsBuilder
from feature_runner import feature_parser, run_feature


def main():
    parser = feature_parser(__doc__)
    parser.add_argument("--text", default="No agent is available. Goodbye.")
    parser.add_argument("--omit", action="store_true", help="Compare with a silent DROP (no announcement configured)")
    args = parser.parse_args()
    builder = TriggerConditionsBuilder().call_fallback(CallFallback.DROP)
    if not args.omit:
        builder.drop_message(args.text)
    try:
        config = builder.build()
    except ValueError as error:
        parser.error(str(error))
    expected = "silent hangup" if args.omit else "the configured announcement followed by hangup"
    run_feature(parser, args, [("drop announcement" if not args.omit else "silent drop", config)],
                f"Call the subscriber and keep listening beyond the unclaimed-call window. Expect {expected}.")


if __name__ == "__main__":
    main()
