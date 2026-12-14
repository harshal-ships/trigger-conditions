# Test trigger conditions — agentduet==1.2.0b2

Each feature has its own runnable Python file. Start one script, generate the
specified traffic, check the result, then stop it before starting the next one.
The files share `feature_runner.py` and `live.py` for connection handling and
logging; each feature's trigger settings are visible in its own file.

If P1's Linphone never rings, start with the
[active connection diagnostic](#linphone-does-not-ring--diagnose_linphonepy).

## 1. Prepare your terminal once

For a fresh clone, use Python 3.12 or newer. Run from the repository root:

```sh
git clone https://github.com/harshal-ships/trigger-conditions.git
cd trigger-conditions
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
```

Edit `.env` with your test connector credentials, then load it:

```sh
set -a
. ./.env
set +a
python -c 'from importlib.metadata import version; print(version("agentduet"))'
```

The version should print `1.2.0b2`. In the original local workspace, reuse the
existing environment and credentials instead:

```sh
cd /Users/harshal/qa/trigger-conditions
source ../.venv/bin/activate
set -a
. ../.env
set +a
```

All commands below run from inside `trigger-conditions`.

The `.env` must supply `AGENTDUET_API_KEY` and `AGENTDUET_CONNECTOR_UUID`.
`AGENTDUET_BASE_URL` is optional. These observer scripts do not need
`DESTINATION_NUMBER` or `AGENTDUET_SUBSCRIBER`: you place calls/send messages
from your test devices. The connector must already be linked to the subscriber
and channels you want to test.

Use a test connector with another phone/account available to generate traffic.
For connect-fallback tests, configure a working destination that can answer.
Run only one SDK client for this connector at a time.

## 2. Follow this workflow for every live test

1. Run one feature command below. `--apply` connects and replaces the connector's routing. Without it, the command only previews the configuration.
2. Wait for `Applied ...; observing ... Generate the test traffic now.`
3. Perform the phone/message action described for that feature.
4. Compare the printed events and actual phone behavior with the expected result.
5. Let the observation window end, or press Ctrl+C. Run the next case only after the previous process and test calls have ended.
6. Reset to SDK defaults when done, or reapply your known original custom configuration.

The default observation window is 90 seconds. Change it with `--seconds 180`.
An incoming call prints `incoming_call`; a subscriber-originated call prints
`outgoing_call`; an incoming message prints `incoming_message`; a recording
prints `recording`. Each completed window prints the observed counts.

The observers deliberately **do not claim or answer calls**. That allows fallback
tests, but means an incoming-call notification alone does not prove answering or
audio works. They also do not send replies. A zero count is not automatically a
pass: first prove the same traffic produces an event with the feature enabled.

`diagnose_linphone.py` is the exception: it actively claims and connects test
calls. Run it separately from the observer scripts.

Configuration remains active after the script exits. `--restore-defaults` asks
for SDK defaults in cleanup; it does not recover the previous custom settings
and can fail while disconnected. Every script sends a complete configuration,
so it also resets unrelated settings to the defaults shown in its preview.

## 3. Run one file per feature

### Linphone does not ring — `diagnose_linphone.py`

This is an active connection check under ALL, not a MISSED_ONLY acceptance test.
Stop other SDK clients for this connector, then run:

```sh
python diagnose_linphone.py --apply --ring-seconds 30
```

**Call flow:** wait for READY → P2 calls P1 → script logs the notification and
claims the call → script explicitly requests `call.connect()` → check whether
P1's Linphone rings → answer on P1 → check audio in both directions.

No destination number is supplied by this script; connect uses the server's
configured destination. Logs include the subscriber/from/to identities so you
can confirm this is P2 calling P1, plus timestamps and command results. It
does not fetch pending recordings.

| Output | What it establishes |
| --- | --- |
| `setup_applied` | Configuration accepted; nothing about SIP ringing yet |
| `incoming_call` | Notification received; check P1/P2 identities |
| `call_claimed` then `connect_requested` | The script attached to the call and attempted the connection command |
| `connect_result` with success true | Server reports a connection; verify Linphone actually answered and audio works |
| `connect_result` with success false | Connection was not confirmed; preserve error_code, error_message and call ID |
| `diagnostic_error` | A stage raised; use its stage, type and message to locate the failure |

After success the script releases the agent, leaving the two human parties
connected. After failure it explicitly ends the unsuccessful test call and
logs that cleanup, unless the server already reported CALL_TERMINATED or the
SDK raised CallClosedError. In those cases it only releases the agent handle;
it does not send a redundant disconnect. A cleanup hangup is not evidence of
MISSED_ONLY fallback.
The diagnostic uses DROP for unclaimed calls so an automatic fallback cannot
be mistaken for its explicit connect request; fallback recording is disabled.
It remains active for 180 seconds unless interrupted.

Record phone behavior separately from the command result. If P1 answers and
P1/P2 speak, but connect_result later says CALL_TERMINATED after hangup, the
audio path worked while the command did not report success. Reproduce by keeping
the answered call open for 20 seconds within the 30-second connection window
and watching whether connect_result arrives before hangup. Preserve the call ID
and timestamps for server-side tracing; do not label this a ringing failure or
assume a particular SDK/server root cause from that result alone.

If active connect works but MISSED_ONLY never rings P1 before notifying the
connector, investigate the server's pre-notification route. If connect fails,
use its error and call ID to inspect the attempted destination/SIP exchange.
`CALL_UNANSWERED` alone does not prove a phone visibly rang. Neither outcome
by itself identifies a specific Linphone setting as the cause.

Afterward, reset defaults or reapply your desired configuration:

```sh
python reset_defaults.py --apply
```

The distinction comes from the [b2 package documentation](https://pypi.org/project/agentduet/1.2.0b2/#description)
and the installed SDK's `Call.connect` implementation. `MISSED_ONLY` filters
notifications after other destinations fail to answer; the observer never
issues a connect command. Adding connect to that observer would change the
test rather than explain why the initial ringing attempt was absent.

### Variant coverage review

`MISSED_ONLY` was already supported; the missing piece was a clear, separate
procedure for each outcome. Recording and drop-message scripts also had fixed
settings that prevented some variants from being selected directly.

| Area | Before this review | Runnable coverage now |
| --- | --- | --- |
| Incoming calls | ALL / MISSED_ONLY / NO supported | Same modes, plus separate guided files for the two MISSED_ONLY outcomes |
| Call fallback | All 3 policies × 3 modes × 2 directions supported | Still in `call_fallback.py`; the missed/unclaimed scenario also has its own file |
| Fallback recording | Recording on/off/undeclared, but mode ALL and policy CONNECT_TO_DESTINATION fixed | All recording states × all modes × all policies × both directions |
| Drop message | Incoming ALL and explicit DROP fixed | Both directions, all modes, explicit DROP with/without text; other policies with `--omit`; invalid text/policy combinations rejected locally |
| Calls + messages independently | Individual settings or numeric matrix cases | `routing_combinations.py` selects all six call/message pairs directly |
| Outbound call/message toggles | On/off already supported | Existing scripts; outbound messages remain reserved in b2 |

These are runnable variants, not claims that live acceptance tests have passed.
Offline tests cover payloads and validation. Server-offline, capacity, refused
notification, recording download/audio, and VoiceAgent integration still need
the fixtures/manual checks in [LIVE_TEST_CASES.md](LIVE_TEST_CASES.md).

### Incoming calls — `inbound_calls.py`

```sh
python inbound_calls.py --mode ALL --apply
python inbound_calls.py --mode MISSED_ONLY --apply
python inbound_calls.py --mode NO --apply
```

Run these separately. Call the subscriber from another phone.

| Mode | What to do | Expected |
| --- | --- | --- |
| ALL | Place an incoming call | `incoming_call` event |
| MISSED_ONLY | First let another destination answer; then make a fresh call and let all destinations miss | No event for the answered call; an event for the missed call |
| NO | Make a fresh incoming call after proving ALL works | No `incoming_call` event |

MISSED_ONLY requires a subscriber routing setup with another destination to
exercise both outcomes. Wait through its full ringing timeout.

### MISSED_ONLY made explicit — two separate files

There are two stages: **routing decides whether a notification reaches this
connector**; **fallback decides what happens when a notified call is not claimed**.
These observer scripts never claim a call. The second scenario below therefore
checks both stages in sequence.

**A. Another destination answers: no notification should reach this connector.**

```sh
python missed_only_answered.py --apply
```

Wait for Applied → call the subscriber → answer at its other configured
destination → confirm audio → hang up. Expect no `incoming_call` event for
that call. This does not test unclaimed-call fallback. If you cannot answer at
another destination, mark the scenario BLOCKED. First establish an ALL positive
control so a disconnected/misconfigured route is not mistaken for a passing test.

**B. Nobody answers: expect a notification, then hangup because this script leaves it unclaimed.**

```sh
python missed_only_unclaimed.py --policy undeclared --apply
```

Wait for Applied → call the subscriber → do not answer anywhere → wait through
the other destinations' full ring timeout → keep the caller on the line.
First expect `incoming_call`. Then expect hangup after the 10-second claim
window measured from notification, not from dialing.

Repeat B with the other two fallback policies, one command at a time:

```sh
python missed_only_unclaimed.py --policy CONNECT_TO_DESTINATION --apply
python missed_only_unclaimed.py --policy DROP --apply
```

All three runs should notify and then hang up. **CONNECT_TO_DESTINATION does
not reconnect an unclaimed incoming MISSED_ONLY call**; the subscriber already
had its opportunity to answer. The default window for these files is 180 seconds;
increase `--seconds` if the configured ringing period needs more time.

### Incoming messages — `inbound_messages.py`

```sh
python inbound_messages.py --enabled on --apply
python inbound_messages.py --enabled off --apply
```

Send a fresh message to the subscriber from another account during each run.
Repeat for WhatsApp and DDUET if both are configured. With `on`, expect
`incoming_message`. With `off`, expect no such event. Calls retain their default
routing in these tests.

### Calls and messages independently — `routing_combinations.py`

Run each command separately. During each window, place a call and send a fresh
message on a configured channel. Use the MISSED_ONLY procedure above for those
two rows. Calls remain unclaimed.

```sh
python routing_combinations.py --calls ALL --messages on --apply
python routing_combinations.py --calls ALL --messages off --apply
python routing_combinations.py --calls MISSED_ONLY --messages on --apply
python routing_combinations.py --calls MISSED_ONLY --messages off --apply
python routing_combinations.py --calls NO --messages on --apply
python routing_combinations.py --calls NO --messages off --apply
```

Calls should follow the selected call mode in every run. Incoming message events
should appear only with `--messages on`, regardless of the call mode.

### Subscriber-originated outgoing calls — `outbound_calls.py`

```sh
python outbound_calls.py --enabled on --apply
python outbound_calls.py --enabled off --apply
```

Dial from the subscriber's own phone/line, outside the SDK. With `on`, expect
`outgoing_call`; with `off`, expect no such event. This flag controls subscriber
call notifications; it does not control whether an SDK application may dial out.

### Outgoing message toggle — `outbound_messages.py`

```sh
python outbound_messages.py --enabled on --apply
python outbound_messages.py --enabled off --apply
```

This is reserved in b2. Check that the setup reaches `Applied` for both values.
Do not expect outgoing-message notifications or infer message-delivery behavior
from this toggle.

### Unclaimed-call fallback — `call_fallback.py`

```sh
python call_fallback.py --policy undeclared --apply
python call_fallback.py --policy CONNECT_TO_DESTINATION --apply
python call_fallback.py --policy DROP --apply
```

Call the subscriber, keep the call open, and leave it unclaimed. After its
10-second claim window, undeclared and CONNECT_TO_DESTINATION should connect
to the configured destination for the default inbound mode ALL. DROP should
hang up. Verify this on the phones as well as in logs.

To test the other inbound modes and subscriber-originated direction:

```sh
python call_fallback.py --policy CONNECT_TO_DESTINATION --mode MISSED_ONLY --apply
python call_fallback.py --policy CONNECT_TO_DESTINATION --mode NO --apply
python call_fallback.py --policy CONNECT_TO_DESTINATION --direction outgoing --apply
python call_fallback.py --policy DROP --direction outgoing --apply
```

For `--direction outgoing`, dial from the subscriber's line. For incoming
MISSED_ONLY/NO, fallback drops the call even with CONNECT_TO_DESTINATION.
These expectations apply when the call reaches fallback; notification gating
still applies. All policy/mode/direction combinations can be selected with the
same flags. The full fallback table is in [LIVE_TEST_CASES.md](LIVE_TEST_CASES.md).

### Fallback recording — `fallback_recording.py`

```sh
python fallback_recording.py --enabled off --apply --seconds 180
python fallback_recording.py --enabled on --apply --seconds 180
python fallback_recording.py --enabled undeclared --apply --seconds 180
```

By default this script selects ALL plus CONNECT_TO_DESTINATION. Call, let fallback connect
to the destination, speak, then hang up within the observation window. With
`on`, obtain the participants' recording consent first: the server supplies no
recording announcement. Expect a new recording after the call ends. With `off`
or `undeclared`, expect no new recording for that call.

Add `--direction outgoing` to repeat with a subscriber-originated call. Older
pending recordings may also appear, so correlate recording IDs with the test
call using recording metadata. The observer does not download, acknowledge,
or delete recordings. Audio/download checks remain manual.

The formerly missing mode/policy variants are now selectable. Examples:

```sh
python fallback_recording.py --enabled on --mode MISSED_ONLY --policy CONNECT_TO_DESTINATION --apply --seconds 180
python fallback_recording.py --enabled on --mode NO --policy CONNECT_TO_DESTINATION --apply --seconds 180
python fallback_recording.py --enabled on --policy DROP --apply --seconds 180
python fallback_recording.py --enabled on --policy undeclared --apply --seconds 180
python fallback_recording.py --enabled on --mode MISSED_ONLY --direction outgoing --policy CONNECT_TO_DESTINATION --apply --seconds 180
```

For incoming MISSED_ONLY, let all other destinations miss; the unclaimed call
should drop and produce no fallback-connected-call recording. Incoming NO also
must not produce such a recording. Explicit DROP has nothing to record. For
ALL plus undeclared fallback, a successfully connected call can be recorded
when recording is on. Subscriber-originated outgoing fallback can connect
under any inbound mode; the last command checks that distinction.

Every combination is selectable: `--enabled on|off|undeclared`,
`--mode ALL|MISSED_ONLY|NO`, `--policy undeclared|CONNECT_TO_DESTINATION|DROP`,
and `--direction incoming|outgoing`. Recording on is not sufficient by itself:
fallback must actually connect the call, and the call must end before its
recording can be checked. Use consented test participants for connecting cases.

### Announcement before dropping — `drop_message.py`

```sh
python drop_message.py --text "No agent is available. Goodbye." --apply
python drop_message.py --omit --apply
```

By default the script selects incoming ALL with explicit DROP. Call the subscriber and listen beyond the
unclaimed-call window. The first run should play your text and hang up. The
second should hang up without a custom announcement.

The formerly missing mode/direction variants are now selectable:

```sh
python drop_message.py --mode MISSED_ONLY --text "No agent is available." --apply --seconds 180
python drop_message.py --direction outgoing --text "No agent is available." --apply
python drop_message.py --mode NO --omit --policy undeclared --apply
python drop_message.py --mode MISSED_ONLY --omit --policy CONNECT_TO_DESTINATION --apply --seconds 180
```

The first run needs all other destinations to miss before this connector is
notified; expect the announcement when explicit DROP fallback runs. In the
second, dial from the subscriber's own line and listen on the originating side.
The last two runs exercise silent dropping without an explicit DROP announcement.
For NO, expect no incoming notification; verify the phone outcome directly.

All three modes and both directions are supported. An announcement requires
explicit DROP fallback: if inbound routing drops the call before that fallback
path runs, it is silent. Do not infer audible playback from setup acceptance.

Local invalid-input checks need no connection and should exit with an error:

```sh
python drop_message.py --text ""
python drop_message.py --text "   "
python drop_message.py --policy undeclared --text "Goodbye"
python drop_message.py --policy CONNECT_TO_DESTINATION --text "Goodbye"
```

Trimmed text must be 1–500 characters. The offline suite checks the length
boundaries, non-string values, and the requirement for explicit DROP.

### Full configuration replacement — `replacement.py`

```sh
python replacement.py --apply --seconds 90
```

This runs two 90-second phases on the same connection:

| Phase | Generate fresh traffic | Expected |
| --- | --- | --- |
| 1: messages disabled, DROP with announcement | Send a message, then call | No message event; call hears “Phase one. Goodbye.” then hangs up |
| 2: SDK defaults | After `Applied 2`, send a new message and place a new call | Message event arrives; unclaimed call connects to destination without the old announcement |

Finish the first call before phase 2. The second setup fully replaces the first.

### Automatic reconnect — `reconnect.py`

```sh
python reconnect.py --apply --seconds 180
```

This selects incoming calls NO, incoming messages on, and outgoing call
notifications on. Establish those results first. Briefly disconnect this
machine's network, restore it, and wait for SDK reconnect logs. Keep the script
running. Repeat fresh traffic: incoming calls should still produce no event,
while messages and subscriber-originated outgoing calls should produce events.
The script sends setup only once. Do not generate your comparison traffic until
reconnection completes.

### Reset after testing — `reset_defaults.py`

```sh
python reset_defaults.py --apply
```

Wait for `Applied SDK defaults`. This enables all incoming calls and incoming
messages, disables outbound notifications, and leaves fallback, recording, and
drop message undeclared. It does not restore your previous custom settings.

## 4. Run automated offline checks

These require no credentials, calls, messages, or connector changes:

```sh
python -m unittest discover -s . -v
```

Run just the SDK tests or runner tests:

```sh
python -m unittest discover -s . -p 'test_trigger_conditions.py' -v
python -m unittest discover -s . -p 'test_live.py' -v
python -m unittest discover -s . -p 'test_feature_scripts.py' -v
```

The SDK suite checks all 288 valid finite configurations, exact setup request
payloads, defaults, builder behavior, immutability, validation and boundary
cases, disconnection/rejection/timeout/cancellation, and VoiceAgent startup.
The routing booleans accept non-booleans locally in b2; a characterization test
records that gap rather than asserting server acceptance.

Offline passes verify SDK behavior with mocked transport. They do not prove
live routing, playback, recording, or server persistence. Live tests have not
been run as part of this setup. Mark results PASS/FAIL/BLOCKED after generating
the required traffic; use [LIVE_TEST_CASES.md](LIVE_TEST_CASES.md) for the full
server checklist, including fault/capacity cases and VoiceAgent integration.

## Advanced: run an exact combination

The original matrix runner remains available when several flags need to change
together. List IDs and payloads, preview one, then apply that exact case:

```sh
python live.py --list
python live.py --case TC001
python live.py --case TC001 --apply --seconds 90
```

The contract comes from the installed `agentduet==1.2.0b2` source and the
[version-specific package documentation](https://pypi.org/project/agentduet/1.2.0b2/).
