"""Khóa và thời hạn cache của báo cáo."""

from app.domain.ports.external_services import BoNhoDem


CUSTOMER_REPORT_TTL_SECONDS = 60
ADMIN_REPORT_TTL_SECONDS = 30
CUSTOMER_REPORTS = ("summary", "expenses-by-category", "monthly-expenses")


def customer_report_key(cache: BoNhoDem, customer_id: int, report: str) -> str:
    return cache.key("report", "customer", customer_id, report)


def admin_report_key(cache: BoNhoDem) -> str:
    return cache.key("report", "admin", "transactions")


async def invalidate_reports(cache: BoNhoDem, *customer_ids: int | None) -> None:
    """Drop cached reports after a SUCCESS transaction (both ends of a transfer + the admin report)."""
    keys = [customer_report_key(cache, cid, report)
            for cid in {c for c in customer_ids if c} for report in CUSTOMER_REPORTS]
    await cache.delete(*keys, admin_report_key(cache))
