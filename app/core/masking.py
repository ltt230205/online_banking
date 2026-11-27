"""Masking helpers for values that must never appear in full in responses or logs."""


def mask_tail(value: str, visible: int = 4) -> str:
    """Keep only the last ``visible`` characters."""
    if len(value) <= visible:
        return "*" * len(value)
    return "*" * (len(value) - visible) + value[-visible:]


def mask_identity(value: str) -> str:
    return mask_tail(value, 4)


def mask_phone(value: str) -> str:
    return mask_tail(value, 3)


def mask_email(value: str) -> str:
    local, at, domain = value.partition("@")
    if not at:
        return mask_tail(value, 2)
    return (local[:1] + "***" if local else "***") + "@" + domain
