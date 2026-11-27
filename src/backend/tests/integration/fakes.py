"""Test doubles shared by test modules."""


class RecordingEmailSender:
    """In-memory replacement for SMTP so tests never open a network connection."""

    channel = "email"

    def __init__(self, outbox: list, fail: bool = False) -> None:
        self.outbox = outbox
        self.fail = fail

    async def send(self, message) -> None:
        self.send_sync(message)

    def send_sync(self, message) -> None:
        if self.fail:
            raise ConnectionRefusedError("SMTP unavailable")
        self.outbox.append(message)
