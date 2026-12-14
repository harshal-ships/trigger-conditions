"""Complete finite toggle matrix for AgentDuet 1.2.0b2 trigger conditions."""

from dataclasses import dataclass
from importlib.metadata import version
from itertools import product

from agentduet import CallFallback, InboundCallMode, TriggerConditionsBuilder

SDK_VERSION = "1.2.0b2"


def require_version():
    installed = version("agentduet")
    if installed != SDK_VERSION:
        raise RuntimeError(f"Expected agentduet=={SDK_VERSION}, found {installed}")


@dataclass(frozen=True)
class Case:
    id: str
    mode: InboundCallMode
    outbound_call: bool
    inbound_message: bool
    outbound_message: bool
    fallback: CallFallback | None
    recording: bool | None
    announcement: bool

    def build(self):
        builder = (
            TriggerConditionsBuilder()
            .inbound_call(self.mode)
            .outbound_call(self.outbound_call)
            .inbound_message(self.inbound_message)
            .outbound_message(self.outbound_message)
        )
        if self.fallback is not None:
            builder.call_fallback(self.fallback)
        if self.recording is not None:
            builder.fallback_recording(self.recording)
        if self.announcement:
            builder.drop_message("No agent is available. Goodbye.")
        return builder.build()

    def expected_frame(self):
        """Explicit wire contract, independent of the SDK serializer."""
        frame = {
            "inboundCall": self.mode.value,
            "outboundCall": self.outbound_call,
            "inboundMessage": self.inbound_message,
            "outboundMessage": self.outbound_message,
        }
        if self.fallback is not None:
            frame["callFallback"] = self.fallback.value
        if self.recording is not None:
            frame["fallbackRecording"] = self.recording
        if self.announcement:
            frame["dropMessage"] = "No agent is available. Goodbye."
        return frame


def all_cases():
    cases = []
    for mode, outgoing, incoming_msg, outgoing_msg, fallback, recording in product(
        InboundCallMode, (False, True), (False, True), (False, True),
        (None, CallFallback.DROP, CallFallback.CONNECT_TO_DESTINATION),
        (None, False, True),
    ):
        for announcement in ((False, True) if fallback is CallFallback.DROP else (False,)):
            cases.append(Case(
                f"TC{len(cases) + 1:03d}", mode, outgoing, incoming_msg,
                outgoing_msg, fallback, recording, announcement,
            ))
    return cases


CASES = {case.id: case for case in all_cases()}
