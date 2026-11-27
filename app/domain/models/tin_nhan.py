from dataclasses import dataclass


@dataclass(frozen=True)
class OutboundMessage:
    user_id: int
    destination: str
    subject: str
    body: str
    event_type: str
    # Safe text without secrets, used when a sender must persist a trace.
    summary: str
