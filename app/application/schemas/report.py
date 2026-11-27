from decimal import Decimal

from pydantic import BaseModel, ConfigDict


class SummaryResponse(BaseModel):
    total_balance: Decimal
    total_income: Decimal
    total_expense: Decimal
    transaction_count: int


class CategoryExpense(BaseModel):
    category: str
    amount: Decimal


class MonthlyExpense(BaseModel):
    month: str
    amount: Decimal


class AdminTransactionReport(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    total_transactions: int
    successful_transactions: int
    failed_transactions: int
    total_transfer_amount: Decimal


class StaffBreakdown(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    transaction_type: str
    status: str
    transaction_count: int
    total_amount: Decimal


class StaffMonthly(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    month: str
    transaction_count: int
    total_amount: Decimal


class StaffDashboard(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    summary: AdminTransactionReport
    breakdown: list[StaffBreakdown]
    monthly: list[StaffMonthly]
    pending_kyc_count: int
