from sqlalchemy import text

from app.infrastructure.persistence.database import engine
from scripts.seed_bulk import seed_bulk


def staff_token(client, username):
    result = client.post("/api/v1/auth/login", json={"username": username, "password": "Admin@123" if username == "admin" else "Employee@123"})
    return {"Authorization": "Bearer " + result.json()["access_token"]}


def test_dashboard_html_and_csp(client):
    response = client.get("/dashboard")
    assert response.status_code == 200 and response.headers["content-type"].startswith("text/html")
    assert '<html lang="vi">' in response.text and 'id="login-form"' in response.text
    policy = response.headers["content-security-policy"]
    assert "script-src 'self' https://cdn.jsdelivr.net" in policy and "unsafe-inline" not in policy
    assert "frame-ancestors 'none'" in policy and response.headers["cache-control"] == "no-store"
    assert "cdn.jsdelivr.net" not in client.get("/api/v1/accounts/1/statement/export").headers.get("content-security-policy", "")


def test_staff_dashboard_totals_and_permissions(client, customer_headers):
    seed_bulk(5, 6)
    url = "/api/v1/reports/staff/dashboard"
    assert client.get(url).status_code == 401
    assert client.get(url, headers=customer_headers).status_code == 403
    admin = client.get(url, headers=staff_token(client, "admin"))
    employee_headers = staff_token(client, "employee")
    employee = client.get(url, headers=employee_headers)
    assert admin.status_code == employee.status_code == 200 and admin.json() == employee.json()
    data = admin.json()
    with engine.connect() as db:
        assert data["pending_kyc_count"] == db.execute(text("SELECT count(*) FROM customers WHERE kyc_status='PENDING' AND NOT is_deleted")).scalar_one()
        assert data["summary"]["total_transactions"] == db.execute(text("SELECT count(*) FROM transactions")).scalar_one()
    assert sum(item["transaction_count"] for item in data["breakdown"]) == data["summary"]["total_transactions"]
    assert data["monthly"] and all(row["transaction_count"] > 0 for row in data["monthly"])
    assert client.get("/api/v1/admin/reports/transactions", headers=employee_headers).status_code == 403
