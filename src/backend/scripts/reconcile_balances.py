"""Reconcile every account balance against its ledger entries.

Checks, per account (entries ordered by created_at, id):
1. continuity: each entry's balance_before equals the previous entry's balance_after;
2. closing: the last entry's balance_after equals accounts.balance;
3. arithmetic is guaranteed by the CHECK ``balance_arithmetic`` and re-verified here.

Legacy demo accounts were seeded with an opening balance but no opening entry; that is
reported as a warning, not an error. Exit code 1 when any error is found.

Run: python -m scripts.reconcile_balances
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
import sys

from sqlalchemy import text

from app.infrastructure.persistence.database import engine


@dataclass
class Report:
    accounts: int = 0
    entries: int = 0
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors


def reconcile() -> Report:
    report = Report()
    with engine.connect() as connection:
        accounts = connection.execute(text("SELECT id, account_number, balance FROM accounts ORDER BY id")).all()
        rows = connection.execute(text(
            "SELECT account_id, entry_type, amount, balance_before, balance_after FROM transaction_entries "
            "ORDER BY account_id, created_at, id"
        )).all()
    by_account: dict[int, list] = {}
    for row in rows:
        by_account.setdefault(row.account_id, []).append(row)
    report.accounts, report.entries = len(accounts), len(rows)
    for account in accounts:
        entries = by_account.get(account.id, [])
        if not entries:
            if account.balance != 0:
                report.warnings.append(f"{account.account_number}: balance {account.balance} has no ledger entries")
            continue
        if entries[0].balance_before != 0:
            report.warnings.append(f"{account.account_number}: opening balance {entries[0].balance_before} predates the ledger")
        previous: Decimal | None = None
        for position, entry in enumerate(entries, start=1):
            sign = 1 if entry.entry_type == "CREDIT" else -1
            if entry.balance_after != entry.balance_before + sign * entry.amount:
                report.errors.append(f"{account.account_number}: entry #{position} arithmetic is wrong")
            if previous is not None and entry.balance_before != previous:
                report.errors.append(
                    f"{account.account_number}: entry #{position} starts at {entry.balance_before}, previous ended at {previous}"
                )
            previous = entry.balance_after
        if previous != account.balance:
            report.errors.append(f"{account.account_number}: ledger ends at {previous}, accounts.balance is {account.balance}")
    return report


def main() -> int:
    report = reconcile()
    print(f"Đối soát {report.accounts} tài khoản, {report.entries} bút toán.")
    for warning in report.warnings:
        print(f"  CẢNH BÁO {warning}")
    for error in report.errors:
        print(f"  LỖI      {error}")
    print("KẾT QUẢ: khớp" if report.ok else f"KẾT QUẢ: {len(report.errors)} lỗi")
    return 0 if report.ok else 1


if __name__ == "__main__":
    sys.exit(main())
