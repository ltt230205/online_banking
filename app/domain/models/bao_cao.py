from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class SummaryRow:
    total_balance: Decimal
    total_income: Decimal
    total_expense: Decimal
    transaction_count: int


@dataclass(frozen=True)
class CategoryExpenseRow:
    category: str
    amount: Decimal


@dataclass(frozen=True)
class MonthlyExpenseRow:
    month: str
    amount: Decimal


@dataclass(frozen=True)
class AdminTransactionReportRow:
    total_transactions: int
    successful_transactions: int
    failed_transactions: int
    total_transfer_amount: Decimal


@dataclass(frozen=True)
class AdminBreakdownRow:
    transaction_type: str
    status: str
    transaction_count: int
    total_amount: Decimal


@dataclass(frozen=True)
class AdminMonthlyRow:
    month: str
    transaction_count: int
    total_amount: Decimal


@dataclass(frozen=True)
class StaffDashboardRow:
    summary: AdminTransactionReportRow
    breakdown: list[AdminBreakdownRow]
    monthly: list[AdminMonthlyRow]
    pending_kyc_count: int
