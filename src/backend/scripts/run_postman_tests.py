"""Prepare local demo fixtures and run the Postman collection with Newman.

Run from src/backend: python -m scripts.run_postman_tests
Use --prepare-only to create a fresh environment for the Postman desktop Runner.
"""

import argparse
from copy import deepcopy
from datetime import UTC, datetime, timedelta, timezone
import json
from pathlib import Path
import secrets
import shutil
import subprocess
from urllib.request import urlopen

from sqlalchemy import inspect, text

from app.core.config import settings
from app.infrastructure.persistence.database import engine
from app.main import app
from scripts.build_postman_collection import build, normalize


BACKEND = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND.parents[1]
LOCAL = REPO_ROOT / ".venv"
ENVIRONMENT = LOCAL / "postman.local.environment.json"
DESKTOP_COLLECTION = LOCAL / "postman.local.collection.json"
METADATA = LOCAL / "postman.run.metadata.json"


def desktop_collection(collection: dict) -> dict:
    """Bundle the public sample CSV as multipart text so Desktop needs no local file permissions.

    Keep the public/Newman collection unchanged; only the generated local copy uses
    an inline multipart body instead of a machine-dependent file path.
    """
    result = deepcopy(collection)
    sample = REPO_ROOT / "docs/templates/invoice_import_sample.csv"
    for group in result["item"]:
        for item in group["item"]:
            request = item["request"]
            body = request.get("body", {})
            if body.get("mode") != "formdata":
                continue
            parts = body.get("formdata", [])
            if len(parts) != 1 or parts[0].get("type") != "file" or (REPO_ROOT / parts[0]["src"]).resolve() != sample.resolve():
                raise ValueError("Desktop bundling supports only the repository's public CSV sample")
            boundary = "OnlineBankingSample" + secrets.token_hex(12)
            request["header"] = [h for h in request["header"] if h["key"].lower() != "content-type"]
            request["header"].append({"key": "Content-Type", "value": "multipart/form-data; boundary=" + boundary})
            request["body"] = {"mode": "raw", "raw": (
                f"--{boundary}\r\n"
                'Content-Disposition: form-data; name="file"; filename="invoice_import_sample.csv"\r\n'
                "Content-Type: text/csv\r\n\r\n" + sample.read_text(encoding="utf-8")
                + f"\r\n--{boundary}--\r\n"
            )}
    return result


def prepare() -> None:
    if settings.app_env.lower() != "development":
        raise SystemExit("Postman demo tests require APP_ENV=development.")
    with urlopen("http://127.0.0.1:8000/health", timeout=20) as response:
        if json.load(response).get("database") != "connected":
            raise SystemExit("Local backend database is unavailable.")
    collection = build()
    schema = inspect(engine)
    table_names = set(schema.get_table_names()) - {"alembic_version"}
    if len(table_names) != 13:
        raise SystemExit("Apply the compact schema migration before testing.")
    invoice_code = "INV-PM-" + secrets.token_hex(6).upper()
    with engine.begin() as connection:
        source = connection.execute(text(
            "SELECT a.balance, a.customer_id FROM accounts a "
            "JOIN customers c ON c.id=a.customer_id JOIN users u ON u.id=c.user_id "
            "WHERE a.account_number='1000000001' AND u.username='customer1' "
            "AND a.status='ACTIVE' AND c.kyc_status='VERIFIED' AND NOT a.is_deleted"
        )).mappings().one_or_none()
        if source is None or source["balance"] < 425000:
            raise SystemExit("Seeded customer1 requires an active account, verified KYC and at least 425000 VND.")
        if not connection.execute(text(
            "SELECT EXISTS(SELECT 1 FROM accounts WHERE account_number='1000000002' "
            "AND status='ACTIVE' AND NOT is_deleted)"
        )).scalar_one():
            raise SystemExit("Missing seeded destination account 1000000002.")
        # Prepare a dedicated bill before the collection starts, without reusing
        # or altering an already-paid invoice. API invoice creation is tested later.
        connection.execute(text(
            "INSERT INTO invoices(customer_id, invoice_code, provider_code, service_type, "
            "customer_reference, billing_period, amount, currency, due_date, status) "
            "VALUES (:customer, :code, 'POSTMAN', 'INTERNET', :code, :period, "
            "275000, 'VND', :due, 'UNPAID')"
        ), {"customer": source["customer_id"], "code": invoice_code,
            "period": datetime.now(UTC).strftime("%Y-%m"),
            "due": (datetime.now(UTC) + timedelta(days=7)).date()})
    environment = json.loads((REPO_ROOT / "docs/postman/online_banking.local.postman_environment.json").read_text(encoding="utf-8"))
    local_values = {
        "admin_password": settings.seed_admin_password.get_secret_value(),
        "employee_password": settings.seed_employee_password.get_secret_value(),
        "customer_password": settings.seed_customer_password.get_secret_value(),
        "invoice_code": invoice_code,
    }
    for value in environment["values"]:
        if value["key"] in local_values:
            value["value"] = local_values[value["key"]]
    ENVIRONMENT.write_text(json.dumps(environment, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    DESKTOP_COLLECTION.write_text(json.dumps(desktop_collection(collection), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    operations = {(method.upper(), normalize(path)) for path, methods in app.openapi()["paths"].items()
                  for method in methods if method in {"get", "post", "put", "delete", "patch"}}
    operations.add(("POST", "/api/v1/auth/token"))
    covered = {(item["request"]["method"], normalize(item["request"]["url"]))
               for group in collection["item"] for item in group["item"]}
    if operations - covered:
        raise SystemExit(f"Collection misses operations: {operations - covered}")
    METADATA.write_text(json.dumps({
        "base_url": "http://127.0.0.1:8000", "invoice_code": invoice_code,
        "started_at": datetime.now(UTC).astimezone(timezone(timedelta(hours=7))).isoformat(),
        "schema": {"business_tables": len(table_names),
                   "columns": sum(len(schema.get_columns(name)) for name in table_names),
                   "foreign_keys": sum(len(schema.get_foreign_keys(name)) for name in table_names)},
        "operations": [{"method": method, "path": path} for method, path in sorted(operations)],
    }, indent=2) + "\n", encoding="utf-8")
    print(f"Prepared fresh invoice {invoice_code}; {len(operations)} API operations.", flush=True)
    print(f"Postman environment: {ENVIRONMENT}", flush=True)
    print(f"Postman Desktop collection: {DESKTOP_COLLECTION}", flush=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepare-only", action="store_true")
    args = parser.parse_args()
    prepare()
    if args.prepare_only:
        return 0
    node = shutil.which("node")
    if not node:
        raise SystemExit("Node.js is required for Newman; alternatively import the prepared files into Postman.")
    if not (LOCAL / "postman-runner/node_modules/newman/package.json").exists():
        npm = shutil.which("npm")
        if not npm:
            raise SystemExit("npm is required to install the local Newman runner.")
        subprocess.run([npm, "install", "--prefix", str(LOCAL / "postman-runner"),
                        "--no-audit", "--no-fund", "newman@6.2.3"], check=True, cwd=REPO_ROOT)
    return subprocess.run([node, str(BACKEND / "scripts/run_collection.cjs"),
                           str(ENVIRONMENT), str(METADATA)], cwd=REPO_ROOT).returncode


if __name__ == "__main__":
    raise SystemExit(main())
