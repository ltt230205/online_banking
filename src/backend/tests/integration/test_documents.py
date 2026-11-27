"""Statement export (HTML/PDF/CSV/XLSX), payment receipt PDF and admin report files."""

import io

from openpyxl import load_workbook

from test_transfers import create_transfer


def login(client, username, password):
    token = client.post("/api/v1/auth/login", json={"username": username, "password": password}).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def completed_transfer(client, headers, description="Test transfer"):
    source = client.get("/api/v1/accounts", headers=headers).json()[0]
    pending = client.post("/api/v1/transfers", headers=headers, json={
        "source_account_id": source["id"], "destination_account_number": "1000000002", "bank_code": "OUR_BANK",
        "amount": "250000", "description": description,
    }).json()
    done = client.post(f"/api/v1/transfers/{pending['transaction_id']}/verify-otp", headers=headers,
                       json={"otp": pending["development_otp"]})
    assert done.status_code == 200
    return source, done.json()


def export(client, headers, account_id, fmt):
    return client.get(f"/api/v1/accounts/{account_id}/statement/export", headers=headers, params={"format": fmt})


def test_statement_pdf_embeds_unicode_font(client, customer_headers):
    source, _ = completed_transfer(client, customer_headers)
    response = export(client, customer_headers, source["id"], "pdf")
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.headers["content-disposition"].startswith("attachment;")
    assert response.content.startswith(b"%PDF") and b"DejaVuSans" in response.content


def test_statement_html_is_escaped_masked_and_has_csp(client, customer_headers):
    source, done = completed_transfer(client, customer_headers, description="<script>alert(1)</script>")
    response = export(client, customer_headers, source["id"], "html")
    assert response.status_code == 200 and response.headers["content-type"].startswith("text/html")
    html = response.text
    assert done["transaction_code"] in html
    assert "<script>alert(1)</script>" not in html and "&lt;script&gt;alert(1)&lt;/script&gt;" in html
    assert "ID000000001" not in html and "*****0001" in html  # masked identity
    assert response.headers["Content-Security-Policy"].startswith("default-src 'self'")
    assert client.get("/static/statement.css").status_code == 200


def test_statement_csv_and_xlsx_match_json_statement(client, customer_headers):
    source, done = completed_transfer(client, customer_headers)
    statement = client.get(f"/api/v1/accounts/{source['id']}/statement", headers=customer_headers).json()
    csv_response = export(client, customer_headers, source["id"], "csv")
    assert csv_response.content.startswith("﻿".encode())
    lines = csv_response.content.decode("utf-8-sig").strip().splitlines()
    assert lines[0] == "Ngày,Mã giao dịch,Nội dung,Ghi nợ,Ghi có,Số dư"
    assert len(lines) == len(statement["transactions"]) + 1 and done["transaction_code"] in csv_response.text

    workbook = load_workbook(io.BytesIO(export(client, customer_headers, source["id"], "xlsx").content))
    assert workbook.sheetnames == ["Sao kê", "Tổng hợp"]
    assert workbook["Sao kê"].max_row == len(statement["transactions"]) + 1
    summary = {row[0]: row[1] for row in workbook["Tổng hợp"].iter_rows(values_only=True)}
    assert summary["Số dư cuối kỳ"] == float(statement["closing_balance"])


def test_statement_export_checks_ownership_and_role(client, customer_headers):
    other = client.get("/api/v1/accounts", headers=login(client, "customer2", "Customer@123")).json()[0]
    assert export(client, customer_headers, other["id"], "pdf").status_code == 403
    staff = login(client, "employee", "Employee@123")
    own = client.get("/api/v1/accounts", headers=customer_headers).json()[0]
    assert export(client, staff, own["id"], "pdf").status_code == 403
    assert export(client, customer_headers, own["id"], "docx").status_code == 422


def test_receipt_only_for_owner_after_success(client, customer_headers):
    account = client.get("/api/v1/accounts", headers=customer_headers).json()[0]
    invoice = next(i for i in client.get("/api/v1/invoices", headers=customer_headers).json()["items"] if i["status"] == "UNPAID")
    pending = client.post("/api/v1/payments", headers=customer_headers,
                          json={"invoice_id": invoice["id"], "account_id": account["id"]}).json()
    receipt_url = f"/api/v1/payments/{pending['payment_id']}/receipt"
    early = client.get(receipt_url, headers=customer_headers)
    assert early.status_code == 409 and early.json()["error"]["code"] == "PAYMENT_NOT_COMPLETED"
    client.post(f"/api/v1/payments/{pending['payment_id']}/verify-otp", headers=customer_headers,
                json={"otp": pending["development_otp"]})
    receipt = client.get(receipt_url, headers=customer_headers)
    assert receipt.status_code == 200 and receipt.content.startswith(b"%PDF")
    assert client.get(receipt_url, headers=login(client, "customer2", "Customer@123")).status_code == 403
    assert client.get("/api/v1/payments/999999/receipt", headers=customer_headers).status_code == 404


def test_admin_report_formats(client, customer_headers):
    completed_transfer(client, customer_headers)
    admin = login(client, "admin", "Admin@123")
    url = "/api/v1/admin/reports/transactions"
    assert client.get(url, headers=admin).json()["successful_transactions"] >= 1
    pdf = client.get(url, headers=admin, params={"format": "pdf"})
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    workbook = load_workbook(io.BytesIO(client.get(url, headers=admin, params={"format": "xlsx"}).content))
    assert workbook.sheetnames == ["Tổng quan", "Theo loại", "Theo tháng"]
    csv_text = client.get(url, headers=admin, params={"format": "csv"}).content.decode("utf-8-sig")
    assert csv_text.startswith("Loại giao dịch,Trạng thái,Số giao dịch,Tổng tiền") and "Chuyển nội bộ" in csv_text
    assert client.get(url, headers=login(client, "employee", "Employee@123"), params={"format": "pdf"}).status_code == 403
