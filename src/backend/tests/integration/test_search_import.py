"""Search/sort/total on list endpoints, CSV/XLSX exports and admin invoice create/import."""

import io
from pathlib import Path

from openpyxl import Workbook, load_workbook
from sqlalchemy import select

from app.infrastructure.persistence.database import SessionLocal
from app.infrastructure.persistence.models import AuditLog, Invoice
from app.application.common import file_export
from test_documents import completed_transfer, login


SAMPLE = Path(__file__).resolve().parents[4] / "docs/templates/invoice_import_sample.csv"


def admin(client):
    return login(client, "admin", "Admin@123")


# ---- search / sort / total ------------------------------------------------------

def test_admin_lists_are_paginated_searchable_and_sorted(client):
    headers = admin(client)
    customers = client.get("/api/v1/admin/customers", headers=headers, params={"q": "trần thị", "page_size": 5}).json()
    assert customers["total"] >= 1 and customers["page_size"] == 5
    assert all("Trần Thị" in c["full_name"] for c in customers["items"])

    by_name = client.get("/api/v1/admin/customers", headers=headers, params={"sort": "-full_name", "page_size": 100}).json()
    names = [c["full_name"] for c in by_name["items"]]
    assert by_name["total"] == 20 and len(names) == 20

    users = client.get("/api/v1/admin/users", headers=headers, params={"q": "employee"}).json()
    assert [u["username"] for u in users["items"]] == ["employee"] and users["total"] == 1

    accounts = client.get("/api/v1/admin/accounts", headers=headers, params={"sort": "-balance", "page_size": 3}).json()
    balances = [float(a["balance"]) for a in accounts["items"]]
    assert balances == sorted(balances, reverse=True) and accounts["total"] == 20


def test_customer_list_masks_identity_and_phone(client):
    item = client.get("/api/v1/admin/customers", headers=admin(client), params={"q": "CUS000001"}).json()["items"][0]
    assert item["identity_number"] == "*******0001" and item["phone"] == "*******001"  # ID000000001, 0900000001


def test_invalid_sort_and_wildcards_are_safe(client, customer_headers):
    bad = client.get("/api/v1/transactions", headers=customer_headers, params={"sort": "amount; DROP TABLE users"})
    assert bad.status_code == 422 and bad.json()["error"]["code"] == "INVALID_QUERY"
    wildcard = client.get("/api/v1/admin/customers", headers=admin(client), params={"q": "%"}).json()
    assert wildcard["total"] == 0  # "%" is matched literally, not as "everything"
    underscore = client.get("/api/v1/admin/users", headers=admin(client), params={"q": "_"}).json()
    assert underscore["total"] == 0


def test_transactions_and_invoices_search_sort(client, customer_headers):
    _, done = completed_transfer(client, customer_headers)
    found = client.get("/api/v1/transactions", headers=customer_headers, params={"q": done["transaction_code"][-6:]}).json()
    assert [t["transaction_code"] for t in found["items"]] == [done["transaction_code"]] and found["total"] == 1
    ordered = client.get("/api/v1/transactions", headers=customer_headers, params={"sort": "amount"}).json()["items"]
    assert [float(t["amount"]) for t in ordered] == sorted(float(t["amount"]) for t in ordered)

    invoices = client.get("/api/v1/invoices", headers=customer_headers, params={"status": "UNPAID", "q": "EVN"}).json()
    assert invoices["total"] == len(invoices["items"]) == 1 and invoices["items"][0]["provider_code"] == "EVN"


# ---- exports -----------------------------------------------------------------------

def test_transaction_and_customer_exports(client, customer_headers):
    completed_transfer(client, customer_headers)
    listing = client.get("/api/v1/transactions", headers=customer_headers).json()
    csv_response = client.get("/api/v1/transactions", headers=customer_headers, params={"format": "csv"})
    assert csv_response.headers["content-type"].startswith("text/csv") and csv_response.content.startswith("﻿".encode())
    assert len(csv_response.content.decode("utf-8-sig").strip().splitlines()) == listing["total"] + 1

    xlsx = client.get("/api/v1/admin/customers", headers=admin(client), params={"format": "xlsx", "q": "CUS00000"})
    sheet = load_workbook(io.BytesIO(xlsx.content))["Khách hàng"]
    rows = list(sheet.iter_rows(values_only=True))
    assert rows[0][3] == "CCCD (che)" and len(rows) == 10
    assert all(str(r[3]).startswith("*****") and str(r[4]).startswith("*******") for r in rows[1:])


def test_export_row_limit(client, customer_headers, monkeypatch):
    monkeypatch.setattr(file_export, "EXPORT_MAX_ROWS", 0)
    completed_transfer(client, customer_headers)
    response = client.get("/api/v1/transactions", headers=customer_headers, params={"format": "csv"})
    assert response.status_code == 422 and response.json()["error"]["code"] == "EXPORT_TOO_LARGE"


# ---- admin invoices ----------------------------------------------------------------------

def test_create_invoice_is_visible_to_customer(client, customer_headers):
    body = {"customer_code": "CUS000001", "provider_code": "EVN", "service_type": "ELECTRICITY",
            "customer_reference": "PE-NEW", "billing_period": "2026-12", "amount": "333000", "due_date": "2026-12-30"}
    created = client.post("/api/v1/admin/invoices", headers=login(client, "employee", "Employee@123"), json=body)
    assert created.status_code == 201 and created.json()["status"] == "UNPAID"
    code = created.json()["invoice_code"]
    assert code.startswith("INV-202612-")
    mine = client.get("/api/v1/invoices", headers=customer_headers, params={"q": code}).json()["items"]
    assert [i["invoice_code"] for i in mine] == [code]
    assert client.post("/api/v1/admin/invoices", headers=admin(client), json={**body, "invoice_code": code}).status_code == 409
    missing = client.post("/api/v1/admin/invoices", headers=admin(client), json={**body, "customer_code": "NOPE999"})
    assert missing.status_code == 404
    assert client.post("/api/v1/admin/invoices", headers=customer_headers, json=body).status_code == 403
    assert client.post("/api/v1/admin/invoices", headers=admin(client), json={**body, "amount": "-1"}).status_code == 422


def upload(client, headers, name, content, dry_run=False):
    return client.post("/api/v1/admin/invoices/import", headers=headers, params={"dry_run": str(dry_run).lower()},
                       files={"file": (name, content)})


def test_import_saves_valid_rows_and_reports_errors(client):
    headers = admin(client)
    csv_text = "\n".join([
        "customer_code,invoice_code,provider_code,service_type,customer_reference,billing_period,amount,due_date",
        "CUS000001,INV-IMP-1,EVN,ELECTRICITY,R1,2026-12,100000,2026-12-20",
        "CUS000002,INV-IMP-2,VNPT,INTERNET,R2,,200000,2026-12-21",
        "CUS000003,INV-IMP-3,EVN,GAS,R3,2026-12,abc,2026-13-01",
        "NOPE0001,INV-IMP-4,EVN,ELECTRICITY,R4,2026-12,100000,2026-12-20",
        "CUS000004,INV-IMP-1,EVN,ELECTRICITY,R5,2026-12,100000,2026-12-20",
        "CUS000005,INV-SEED-0005,EVN,ELECTRICITY,R6,2026-12,100000,2026-12-20",
        ",,,,,,,",
    ])
    dry = upload(client, headers, "batch.csv", csv_text.encode(), dry_run=True).json()
    assert (dry["total_rows"], dry["valid_rows"], dry["created"], dry["failed"]) == (6, 2, 0, 4)
    with SessionLocal() as session:
        assert session.scalar(select(Invoice).where(Invoice.invoice_code == "INV-IMP-1")) is None

    result = upload(client, headers, "batch.csv", ("﻿" + csv_text).encode()).json()
    by_row = {r["row"]: r for r in result["rows"]}
    assert result["created"] == 2 and [by_row[2]["status"], by_row[3]["status"]] == ["CREATED", "CREATED"]
    assert by_row[4]["status"] == "ERROR" and any(e.startswith("service_type") for e in by_row[4]["errors"])
    assert any(e.startswith("amount") for e in by_row[4]["errors"]) and any(e.startswith("due_date") for e in by_row[4]["errors"])
    assert "không tìm thấy khách hàng" in by_row[5]["errors"][0]
    assert "bị trùng trong file" in by_row[6]["errors"][0]
    assert "đã tồn tại" in by_row[7]["errors"][0]
    with SessionLocal() as session:
        actions = session.scalars(select(AuditLog.action).where(AuditLog.action.like("INVOICE_IMPORT%"))).all()
    assert sorted(actions) == ["INVOICE_IMPORTED", "INVOICE_IMPORT_DRY_RUN"]


def test_import_xlsx_and_sample_file(client):
    headers = login(client, "employee", "Employee@123")
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["customer_code", "invoice_code", "provider_code", "service_type", "customer_reference", "amount", "due_date"])
    from datetime import date
    sheet.append(["CUS000007", "INV-XLSX-1", "VIETTEL", "PHONE", "VT7", 150000.5, date(2026, 12, 15)])
    buffer = io.BytesIO()
    workbook.save(buffer)
    result = upload(client, headers, "batch.xlsx", buffer.getvalue()).json()
    assert result["created"] == 1 and result["rows"][0]["invoice_id"]

    sample = upload(client, headers, SAMPLE.name, SAMPLE.read_bytes(), dry_run=True).json()
    assert sample["total_rows"] == sample["valid_rows"] == 4


def test_import_rejects_bad_files(client):
    headers = admin(client)
    assert upload(client, headers, "x.txt", b"a,b").json()["error"]["code"] == "UNSUPPORTED_FILE"
    assert upload(client, headers, "x.csv", b"customer_code,amount\nCUS000001,1").json()["error"]["code"] == "MISSING_COLUMNS"
    assert upload(client, headers, "x.csv", "a\xe9".encode("latin-1")).json()["error"]["code"] == "INVALID_ENCODING"
    assert upload(client, headers, "x.xlsx", b"not a zip").json()["error"]["code"] == "INVALID_FILE"
    big = upload(client, headers, "x.csv", b"0" * (2 * 1024 * 1024 + 10))
    assert big.status_code == 413
    assert upload(client, login(client, "customer1", "Customer@123"), "x.csv", b"a").status_code == 403
