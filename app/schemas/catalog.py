from pydantic import BaseModel


class BankItem(BaseModel):
    code: str
    name: str
    internal: bool


class InvoiceProviderItem(BaseModel):
    provider_code: str
    service_type: str
    invoice_count: int


class CatalogResponse(BaseModel):
    banks: list[BankItem]
    invoice_providers: list[InvoiceProviderItem]
    service_types: list[str]
    invoice_statuses: list[str]
    transaction_types: list[str]
    transaction_statuses: list[str]
    account_types: list[str]
    kyc_statuses: list[str]
