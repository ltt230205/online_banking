"""Định dạng ngày giờ và tiền theo kiểu Việt Nam."""

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal


VN_TZ = timezone(timedelta(hours=7), "ICT")  # Vietnam has no daylight saving time


def local_time(value: datetime) -> datetime:
    return value.astimezone(VN_TZ)


def fmt_datetime(value: datetime | None) -> str:
    return local_time(value).strftime("%d/%m/%Y %H:%M") if value else ""


def fmt_date(value: date | datetime | None) -> str:
    if value is None:
        return ""
    if isinstance(value, datetime):
        value = local_time(value)
    return value.strftime("%d/%m/%Y")


def fmt_money(value: Decimal | int | None) -> str:
    if value is None:
        return ""
    return f"{Decimal(value):,.0f}".replace(",", ".")


def format_vnd(amount: Decimal) -> str:
    return f"{amount:,.0f}".replace(",", ".")
