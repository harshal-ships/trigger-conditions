# Server acceptance checklist

Status for all cases below: **NOT RUN**. These require a real test connector,
test callers/message senders, and in some cases server fault/capacity controls.
The offline suite cannot establish these results.

Use `live.py --list` to select the desired payload. The observer does not claim
or answer calls, so use a separate answering test application when a case needs
claiming (one connected client at a time). Record case ID, server/environment,
time, stimulus, expected result, observed result, and PASS/FAIL/BLOCKED.

## Routing

| ID | Setup and stimulus | Expected result |
| --- | --- | --- |
| L01 | `ALL`; call the subscriber | Incoming notification received |
| L02 | `MISSED_ONLY`; another destination answers | No incoming notification |
| L03 | `MISSED_ONLY`; all other destinations miss | Incoming notification received |
| L04 | `NO`; call the subscriber | No incoming notification |
| L05 | Incoming messages enabled; send WhatsApp then DDUET where configured | Incoming message notification for each supported channel |
| L06 | Incoming messages disabled; repeat known-good stimuli | No incoming message notification |
| L07 | Repeat L01–L06 across all six call/message routing pairs | Call and message controls operate independently |
| L08 | Outbound calls enabled; subscriber dials from its own line | Outgoing notification received |
| L09 | Outbound calls disabled; repeat L08 | No outgoing notification |
| L10 | Toggle outbound messages, subscriber sends a message | Reserved in b2; no functional delivery assertion |
| L11 | Disable all routing flags; application places a call and sends a message using its session | Outbound SDK operations still work with valid channel/session configuration |

For every no-notification assertion, establish an enabled positive control,
wait for previous traffic to finish, then use a fresh identifiable stimulus.
Use an observation window longer than the configured ringing/routing delay.

## Fallback

For each policy row below, repeat with: connector offline after applying the
config; online but no call claim within the documented 10-second claim window;
server-refused notification (requires a fault fixture); and connector capacity
held for the server's documented 15-second wait. The live observer directly
supports the unclaimed case. Timing starts at the corresponding server event,
not necessarily when the tester begins dialing.

| Call direction | Inbound mode | Undeclared fallback | CONNECT_TO_DESTINATION | DROP |
| --- | --- | --- | --- | --- |
| Incoming | ALL | Connect without agent | Connect without agent | Hang up |
| Incoming | MISSED_ONLY | Hang up | Hang up | Hang up |
| Incoming | NO | Hang up | Hang up | Hang up |
| Subscriber-originated outgoing | Any | Connect without agent | Connect without agent | Hang up |

The table applies when the call reaches fallback; notification gating still
applies. Verify the destination actually receives audio when connected and
that no agent has claimed the call. For a control, claim promptly in an
answering application and confirm fallback does not take over that call.

## Recording and announcement

| ID | Setup and stimulus | Expected result |
| --- | --- | --- |
| L12 | A fallback-connected call; recording undeclared, then false | No new recording associated with either call |
| L13 | Same connected flow; recording true with participant consent | After hangup, a recording notification and downloadable audio containing the test call |
| L14 | A dropped call; recording true | No fallback-connected-call recording |
| L15 | Explicit DROP and valid drop message | Caller hears the configured announcement, then hangup |
| L16 | Explicit DROP without drop message | Hangup without custom announcement |
| L17 | Incoming call dropped by inbound mode rather than explicit DROP | Silent hangup |
| L18 | Drop text lengths 1 and 500; whitespace-padded valid text | Server accepts; trimmed text is used; verify actual playback |

The observer counts recordings without downloading or acknowledging them.
Existing pending recordings may appear: correlate `recording_id` with server
metadata/call IDs before attributing one to this test. Download/playback and
recording lifecycle checks need the SDK recording APIs or a separate harness.

## Direct scripts for the added variants

| Checklist area | Script / options |
| --- | --- |
| L02: answered elsewhere under MISSED_ONLY | `missed_only_answered.py --apply` |
| L03 plus unclaimed fallback, each policy | `missed_only_unclaimed.py --policy undeclared\|CONNECT_TO_DESTINATION\|DROP --apply` (choose one value) |
| L07: all six call/message pairs | `routing_combinations.py --calls ALL\|MISSED_ONLY\|NO --messages on\|off --apply` (choose one value per flag) |
| L12–L14: recording across modes, policies, directions | `fallback_recording.py` now accepts `--mode`, `--policy`, and `--direction` with any recording state |
| L15–L17: announcement, silent drops, other direction/modes | `drop_message.py` now accepts `--mode`, `--direction`, and `--policy`; text without explicit DROP fails locally |

These scripts add accessible entry points. Their presence does not change any
NOT RUN status above. See README for copyable commands and expected outcomes.

## Persistence, replacement, and integration

| ID | Procedure | Expected result |
| --- | --- | --- |
| L19 | Apply config A; apply different config B with `--then-case` | New traffic follows B, not a merge with A |
| L20 | Set explicit fallback/recording/announcement; replace with defaults | Optional settings return to undeclared; no recording or custom announcement on new calls |
| L21 | Apply config; interrupt only the control connection; allow automatic reconnect | Same routing policy without application resubmission |
| L22 | Apply config; stop process; restart observer with a custom harness that skips setup | Server retains selected policy |
| L23 | Start `VoiceAgent` with a chosen inbound mode after custom message flags | Startup applies that mode and resets other fields to SDK defaults |
| L24 | Start `VoiceAgent(inbound=None)` after custom config | Startup leaves connector trigger config unchanged |
| L25 | Submit deliberately malformed enum, recording flag, or drop text through a raw protocol fixture | Server rejects; previously accepted routing remains active |
| L26 | Disconnect during setup or force request timeout | SDK reports failure; inspect actual routing before retrying because outcome can be ambiguous |
| L27 | Reapply the same config twice | Stable routing with no extra notification caused just by setup |
| L28 | Restore the connector's known pre-test configuration | Positive-control traffic follows original routing |

L22 cannot use `live.py --apply`: that command intentionally sends a new setup.
L25 requires a raw fixture because the SDK rejects most such inputs locally.
Do not call server persistence or rejection handling verified based solely on
the mocked offline tests.
