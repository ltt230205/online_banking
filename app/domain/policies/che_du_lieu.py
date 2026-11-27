"""Masking helpers for values that must never appear in full in responses or logs."""

from dataclasses import replace

from app.domain.models.khach_hang import CustomerRow


def mask_tail(value: str, visible: int = 4) -> str:
    """Keep only the last ``visible`` characters."""
    if len(value) <= visible:
        return "*" * len(value)
    return "*" * (len(value) - visible) + value[-visible:]


def mask_identity(value: str) -> str:
    return mask_tail(value, 4)


def mask_phone(value: str) -> str:
    return mask_tail(value, 3)


def mask_customer(customer: CustomerRow) -> CustomerRow:
    """Staff views and exports show only the last digits of identity number and phone."""
    return replace(customer, identity_number=mask_identity(customer.identity_number), phone=mask_phone(customer.phone))


def mask_email(value: str) -> str:
    local, at, domain = value.partition("@")
    if not at:
        return mask_tail(value, 2)
    return (local[:1] + "***" if local else "***") + "@" + domain
