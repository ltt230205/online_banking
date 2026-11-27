"""Export the live PostgreSQL schema to DBML and a positioned ChartDB diagram.

Read-only: only PostgreSQL catalog metadata is inspected; no customer rows,
passwords, connection URLs, or banking data are exported.
Run from the repository root: python -m scripts.export_database_diagram
"""

from datetime import UTC, datetime
import json
from pathlib import Path

from sqlalchemy import inspect

from app.infrastructure.persistence.database import engine


OUTPUT = Path(__file__).resolve().parents[3] / "docs" / "diagrams"
ORDER = [
    "roles", "users", "customers",
    "kyc_requests", "accounts", "payees", "transactions", "transaction_entries",
    "invoices", "payments", "otp_codes", "notifications", "audit_logs",
]
POSITIONS = {
    "roles": (100, 90), "users": (600, 90),
    "customers": (1100, 90), "kyc_requests": (1600, 90),
    "payees": (100, 690), "accounts": (600, 690),
    "transactions": (1100, 690), "transaction_entries": (1600, 690),
    "notifications": (100, 1290), "audit_logs": (600, 1290),
    "invoices": (1100, 1290), "payments": (1600, 1290), "otp_codes": (2100, 1290),
}
GROUPS = [
    ("bank-auth", "Đăng nhập và vai trò", "#8eb7ff", (40, 20, 970, 510), ("roles", "users")),
    ("bank-kyc", "Khách hàng và KYC", "#75b8a4", (1040, 20, 970, 510), ("customers", "kyc_requests")),
    ("bank-accounts", "Tài khoản và người nhận", "#dfb36e", (40, 620, 970, 510), ("payees", "accounts")),
    ("bank-transfers", "Chuyển tiền và sổ phát sinh", "#e49a77", (1040, 620, 970, 510), ("transactions", "transaction_entries")),
    ("bank-tracking", "Thông báo và audit", "#9ea9bd", (40, 1220, 970, 510), ("notifications", "audit_logs")),
    ("bank-payments", "Hóa đơn và xác thực thanh toán", "#b098d1", (1040, 1220, 1470, 510), ("invoices", "payments", "otp_codes")),
]
NOTES = {
    "roles": "Vai trò ADMIN / EMPLOYEE / CUSTOMER.",
    "users": "Tài khoản đăng nhập; password_hash là mật khẩu đã băm.",
    "customers": "Hồ sơ khách hàng; CCCD/SĐT là ciphertext Fernet, hai blind index HMAC giữ UNIQUE.",
    "kyc_requests": "Lịch sử yêu cầu KYC và nhân viên xét duyệt.",
    "accounts": "Tài khoản ngân hàng; balance là số dư hiện tại.",
    "payees": "Danh bạ người thụ hưởng; linked_account_id chỉ liên kết tài khoản nội bộ.",
    "transactions": "Giao dịch nghiệp vụ; source/destination có thể NULL tùy loại giao dịch.",
    "transaction_entries": "Sổ giao dịch DEBIT/CREDIT với số dư trước và sau của từng account.",
    "invoices": "Hóa đơn cần thanh toán của khách hàng.",
    "payments": "Mỗi invoice có nhiều lần thử; tối đa một payment SUCCESS nhờ partial unique index.",
    "otp_codes": "OTP/token reset chỉ lưu HMAC; mã mới v2$ dùng OTP_HASH_KEY riêng; không đồng thời có transaction_id và payment_id.",
    "notifications": "Thông báo người dùng; read_at NULL là chưa đọc, API tính is_read.",
    "audit_logs": "Nhật ký thao tác; user_id có thể NULL cho sự kiện hệ thống.",
}


def quote(value: str) -> str:
    return "'" + value.replace("\\", "\\\\").replace("'", "\\'").replace("\n", "\\n") + "'"


def color(table: str) -> str:
    for _, _, group_color, _, tables in GROUPS:
        if table in tables:
            return group_color
    return "#8eb7ff"


def main() -> None:
    inspector = inspect(engine)
    available = set(inspector.get_table_names(schema="public")) - {"alembic_version"}
    names = [name for name in ORDER if name in available] + sorted(available - set(ORDER))
    diagram = {
        "id": "online-banking-schema", "name": "Online Banking — PostgreSQL",
        "databaseType": "postgresql", "createdAt": datetime.now(UTC).isoformat(),
        "updatedAt": datetime.now(UTC).isoformat(), "tables": [], "relationships": [],
        "dependencies": [], "areas": [], "customTypes": [],
    }
    lines = [
        "// Generated from the live PostgreSQL catalog by scripts/export_database_diagram.py.",
        "// No banking records or connection credentials are included.",
        "// Partial indexes and PostgreSQL CHECK expressions are retained as table notes.",
        "Project online_banking {", "  database_type: 'PostgreSQL'",
        f"  Note: 'Online Banking: {len(names)} business tables; alembic_version is excluded.'", "}", "",
    ]
    foreign_keys = []
    timestamp = int(datetime.now(UTC).timestamp() * 1000)
    diagram["areas"] = [
        {"id": group_id, "name": label, "x": box[0], "y": box[1],
         "width": box[2], "height": box[3], "color": group_color, "order": order}
        for order, (group_id, label, group_color, box, _) in enumerate(GROUPS)
    ]
    unique_by_table = {}
    for order, name in enumerate(names):
        columns = inspector.get_columns(name, schema="public")
        primary = inspector.get_pk_constraint(name, schema="public")
        pk = primary["constrained_columns"]
        uniques = inspector.get_unique_constraints(name, schema="public")
        indexes = inspector.get_indexes(name, schema="public")
        unique_columns = {
            item["column_names"][0] for item in uniques if len(item["column_names"]) == 1
        }
        unique_by_table[name] = unique_columns
        fk_list = inspector.get_foreign_keys(name, schema="public")
        foreign_keys.extend((name, fk) for fk in fk_list)
        table_notes = [NOTES.get(name, name)]
        table_notes.extend(
            f"CHECK {check['name']}: {check['sqltext']}"
            for check in inspector.get_check_constraints(name, schema="public")
        )
        partial = [index for index in indexes if index.get("dialect_options", {}).get("postgresql_where")]
        table_notes.extend(
            f"{'UNIQUE ' if index['unique'] else ''}PARTIAL INDEX {index['name']} "
            f"({', '.join(index['column_names'])}) WHERE {index['dialect_options']['postgresql_where']}"
            for index in partial
        )
        table = {
            "id": name, "name": name, "schema": "public", "order": order,
            "x": POSITIONS.get(name, (order * 550, 3200))[0],
            "y": POSITIONS.get(name, (order * 550, 3200))[1],
            "width": 360, "expanded": False, "fields": [], "indexes": [],
            "parentAreaId": next((group_id for group_id, _, _, _, tables in GROUPS if name in tables), None),
            "color": color(name), "isView": False, "createdAt": timestamp,
            "comments": "\n".join(table_notes),
        }
        lines.append(f"Table {name} {{")
        for column in columns:
            field_name = column["name"]
            sql_type = str(column["type"].compile(dialect=engine.dialect)).lower()
            dbml_type = '"' + sql_type + '"' if " " in sql_type else sql_type
            options = []
            # The named primary key is emitted once in the indexes block below.
            options.append("null" if column["nullable"] else "not null")
            if field_name in unique_columns:
                options.append("unique")
            if column.get("autoincrement"):
                options.append("increment")
            elif column.get("default") is not None:
                options.append("default: `" + str(column["default"]) + "`")
            if column.get("comment"):
                options.append("note: " + quote(column["comment"]))
            lines.append(f"  {field_name} {dbml_type} [{', '.join(options)}]")
            base_type = sql_type.split("(")[0].strip()
            if base_type == "timestamp with time zone":
                base_type = "timestamptz"
            elif base_type == "timestamp without time zone":
                base_type = "timestamp"
            field = {
                "id": f"{name}.{field_name}", "name": field_name,
                "type": {"id": base_type, "name": base_type, "usageLevel": 1},
                "primaryKey": field_name in pk, "unique": field_name in unique_columns or (field_name in pk and len(pk) == 1),
                "nullable": column["nullable"], "createdAt": timestamp,
                "increment": bool(column.get("autoincrement")),
                "default": column.get("default"),
            }
            for attribute in ("length", "precision", "scale"):
                value = getattr(column["type"], attribute, None)
                if value is not None:
                    field[{"length": "characterMaximumLength"}.get(attribute, attribute)] = str(value) if attribute == "length" else value
            table["fields"].append(field)
        regular_indexes = [index for index in indexes if index not in partial]
        lines.append("  indexes {")
        lines.append(f"    ({', '.join(pk)}) [pk, name: {quote(primary['name'])}]")
        table["indexes"].append({
            "id": f"{name}.pk", "name": primary["name"],
            "fieldIds": [f"{name}.{field}" for field in pk], "unique": True,
            "isPrimaryKey": True, "createdAt": timestamp,
        })
        for index in regular_indexes:
            if not all(index["column_names"]):
                continue
            settings = ["name: " + quote(index["name"])]
            if index["unique"]:
                settings.append("unique")
            lines.append(f"    ({', '.join(index['column_names'])}) [{', '.join(settings)}]")
            table["indexes"].append({
                "id": f"{name}.{index['name']}", "name": index["name"],
                "fieldIds": [f"{name}.{field}" for field in index["column_names"]],
                "unique": index["unique"], "createdAt": timestamp,
            })
        lines.extend(["  }", "  Note: " + quote("\n".join(table_notes)), "}", ""])
        diagram["tables"].append(table)
    for child, fk in foreign_keys:
        parent = fk["referred_table"]
        child_column = fk["constrained_columns"][0]
        parent_column = fk["referred_columns"][0]
        one_to_one = child_column in unique_by_table[child]
        relation = f"{parent}.{parent_column} - {child}.{child_column}" if one_to_one else f"{child}.{child_column} > {parent}.{parent_column}"
        action = fk.get("options", {}).get("ondelete", "NO ACTION").lower()
        lines.append(f"Ref {fk['name']}: {relation} [delete: {action}]")
        diagram["relationships"].append({
            "id": fk["name"], "name": fk["name"],
            "sourceSchema": "public", "targetSchema": "public",
            "sourceTableId": child, "targetTableId": parent,
            "sourceFieldId": f"{child}.{child_column}", "targetFieldId": f"{parent}.{parent_column}",
            "sourceCardinality": "one" if one_to_one else "many", "targetCardinality": "one",
            "createdAt": timestamp,
        })
    OUTPUT.mkdir(parents=True, exist_ok=True)
    (OUTPUT / "online_banking.dbml").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (OUTPUT / "online_banking.chartdb.json").write_text(json.dumps(diagram, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    export_mermaid(diagram)
    count = sum(len(table["fields"]) for table in diagram["tables"])
    print(f"Exported {len(names)} tables, {count} columns, {len(foreign_keys)} foreign keys to {OUTPUT}")


def export_mermaid(diagram: dict) -> None:
    """Keep the repository's Mermaid ERD generated from the same inspected catalog."""
    foreign_fields = {edge["sourceFieldId"] for edge in diagram["relationships"]}
    lines = ["%% Generated from PostgreSQL by scripts/export_database_diagram.py; no customer data.", "erDiagram"]
    for table in diagram["tables"]:
        lines.append(f"    {table['name']} {{")
        for field in table["fields"]:
            kind = field["type"]["name"].replace(" ", "_")
            keys = (["PK"] if field["primaryKey"] else []) + (["FK"] if field["id"] in foreign_fields else [])
            if field["unique"] and not field["primaryKey"]:
                keys.append("UK")
            lines.append(f"        {kind} {field['name']}" + (" " + ", ".join(keys) if keys else ""))
        lines.append("    }")
    for edge in diagram["relationships"]:
        cardinality = "o|" if edge["sourceCardinality"] == "one" else "o{"
        lines.append(f"    {edge['targetTableId']} ||--{cardinality} {edge['sourceTableId']} : {edge['sourceFieldId'].split('.')[-1]}")
    (OUTPUT / "erd.mmd").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
