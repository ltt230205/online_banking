"""Deterministic bulk demo data: customers ``kh0001…`` with 6–12 months of ledger history.

Rules that keep the ledger consistent with ``accounts.balance``:

* every bulk account starts at 0; its first entry is an opening DEPOSIT;
* events are simulated in time order with balances held in memory, so every entry
  satisfies ``balance_after = balance_before ± amount`` and never goes negative;
* the account row is written with the balance of its last entry;
* internal transfers only connect customers created in the same run, and a customer
  that already exists is skipped entirely, so re-running never duplicates data.

The original demo data (admin, employee, customer1..20) is not touched.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
import random

from pwdlib import PasswordHash
from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core.config import settings
from app.infrastructure.security.encryption import blind_index, encrypt_field
from app.infrastructure.persistence.database import engine


TABLES = (
    "roles", "users", "customers", "kyc_requests", "accounts", "payees", "transactions",
    "transaction_entries", "invoices", "payments", "otp_codes", "notifications", "audit_logs",
)
FAMILY = ("Nguyễn", "Trần", "Lê", "Phạm", "Hoàng", "Huỳnh", "Phan", "Vũ", "Võ", "Đặng", "Bùi", "Đỗ", "Hồ", "Ngô", "Dương", "Lý")
MIDDLE = ("Văn", "Thị", "Minh", "Thu", "Quốc", "Ngọc", "Đức", "Thanh", "Gia", "Khánh", "Anh", "Bảo", "Hải", "Mỹ")
GIVEN = ("An", "Bình", "Cường", "Dung", "Huy", "Lan", "Minh", "Nga", "Phúc", "Quỳnh", "Sơn", "Trang", "Trung",
         "Yến", "Nam", "Linh", "Long", "My", "Kiệt", "Vy", "Tâm", "Hà", "Khoa", "Ngân", "Phong", "Thảo")
CITIES = ("Hà Nội", "Hải Phòng", "Đà Nẵng", "TP. Hồ Chí Minh", "Cần Thơ", "Huế", "Nha Trang", "Biên Hòa")
SERVICES = (("EVN", "ELECTRICITY", 250_000, 1_200_000), ("SAWACO", "WATER", 80_000, 350_000),
            ("VNPT", "INTERNET", 180_000, 400_000), ("VIETTEL", "PHONE", 100_000, 500_000))
EXTERNAL_BANKS = ("VCB", "TCB", "ACB", "MBB", "BIDV")
MONTHLY_FEE = Decimal("11000")


def username(i: int) -> str:
    return f"kh{i:04d}"


def customer_code(i: int) -> str:
    return f"KH{i:06d}"


def account_number(i: int) -> str:
    return f"20{i:08d}"


@dataclass
class Event:
    at: datetime
    kind: str
    source: int | None = None            # bulk index of the debited customer
    destination: int | None = None       # bulk index of the credited customer
    amount: Decimal = Decimal("0")
    description: str = ""
    invoice: int | None = None           # position in the invoice list
    external: tuple[str, str, str] | None = None  # (bank_code, account_number, name)
    fails: bool = False


@dataclass
class Plan:
    customers: list[dict] = field(default_factory=list)
    invoices: list[dict] = field(default_factory=list)
    events: list[Event] = field(default_factory=list)


def _money(rng: random.Random, low: int, high: int, step: int = 1000) -> Decimal:
    return Decimal(rng.randrange(low // step, high // step + 1) * step)


def _at(rng: random.Random, day: date, hour_low: int = 7, hour_high: int = 22) -> datetime:
    return datetime(day.year, day.month, day.day, rng.randint(hour_low, hour_high), rng.randint(0, 59),
                     rng.randint(0, 59), tzinfo=UTC)


def _month_starts(months: int, now: datetime) -> list[date]:
    first = date(now.year, now.month, 1)
    starts = []
    for back in range(months - 1, -1, -1):
        y, m = first.year, first.month - back
        while m <= 0:
            y, m = y - 1, m + 12
        starts.append(date(y, m, 1))
    return starts


def build_plan(indices: list[int], months: int, rng_seed: int, now: datetime) -> Plan:
    """Pure function: same inputs → same plan. No database access."""
    plan = Plan()
    starts = _month_starts(months, now)
    verified: list[int] = []
    for i in indices:
        rng = random.Random(f"{rng_seed}:{i}")
        name = f"{rng.choice(FAMILY)} {rng.choice(MIDDLE)} {rng.choice(GIVEN)}"
        pending = rng.random() < 0.05
        joined = _at(rng, starts[0] + timedelta(days=rng.randint(0, 9)), 8, 11)
        services = rng.sample(SERVICES, 2)
        plan.customers.append({
            "i": i, "name": name, "pending": pending, "joined": joined,
            "dob": date(1975 + rng.randint(0, 30), rng.randint(1, 12), rng.randint(1, 28)),
            "city": rng.choice(CITIES), "services": services,
        })
        if not pending:
            verified.append(i)

    for customer in plan.customers:
        i = customer["i"]
        if customer["pending"]:
            continue
        rng = random.Random(f"{rng_seed}:{i}:events")
        joined = customer["joined"]
        plan.events.append(Event(joined + timedelta(minutes=5), "DEPOSIT", destination=i,
                                 amount=_money(rng, 5_000_000, 40_000_000, 100_000), description="Nộp tiền mở tài khoản"))
        salary = _money(rng, 8_000_000, 30_000_000, 500_000)
        for start in starts:
            end = (start.replace(day=28) + timedelta(days=4)).replace(day=1)
            last_day = (end - timedelta(days=1)).day

            def when(day: int, low: int = 7, high: int = 22) -> datetime | None:
                moment = _at(rng, start.replace(day=min(day, last_day)), low, high)
                return moment if joined < moment < now else None

            if (at := when(rng.randint(3, 6), 8, 10)):
                plan.events.append(Event(at, "DEPOSIT", destination=i, amount=salary,
                                         description=f"Lương tháng {start:%m/%Y}"))
            for _ in range(rng.randint(1, 3)):
                peers = [p for p in verified if p != i]
                if peers and (at := when(rng.randint(1, last_day))):
                    peer = rng.choice(peers)
                    plan.events.append(Event(at, "INTERNAL_TRANSFER", source=i, destination=peer,
                                             amount=_money(rng, 100_000, 3_000_000, 10_000),
                                             description=rng.choice(("Chuyển tiền", "Trả tiền ăn", "Góp quỹ", "Hoàn tiền"))))
            if rng.random() < 0.6 and (at := when(rng.randint(1, last_day))):
                bank = rng.choice(EXTERNAL_BANKS)
                plan.events.append(Event(at, "INTERBANK_TRANSFER", source=i, amount=_money(rng, 200_000, 5_000_000, 10_000),
                                         description="Chuyển liên ngân hàng",
                                         external=(bank, f"{rng.randint(10**9, 10**10 - 1)}", "Người nhận ngoài hệ thống"),
                                         fails=rng.random() < 0.05))
            if rng.random() < 0.5 and (at := when(rng.randint(1, last_day))):
                plan.events.append(Event(at, "WITHDRAWAL", source=i, amount=_money(rng, 500_000, 5_000_000, 100_000),
                                         description="Rút tiền ATM"))
            for provider, service, low, high in customer["services"]:
                due = start.replace(day=min(20, last_day))
                position = len(plan.invoices)
                plan.invoices.append({
                    "i": i, "code": f"INV-BULK-{i:04d}-{start:%Y%m}-{service[:3]}", "provider": provider,
                    "service": service, "reference": f"{provider}{i:06d}", "period": f"{start:%Y-%m}",
                    "amount": _money(rng, low, high), "due": due,
                })
                pay_day = rng.randint(10, min(25, last_day))
                if rng.random() < 0.9 and (at := when(pay_day)):
                    plan.events.append(Event(at, "BILL_PAYMENT", source=i, amount=plan.invoices[position]["amount"],
                                             invoice=position, description=f"Thanh toán hóa đơn {provider} {start:%m/%Y}"))
            if (at := when(last_day, 23, 23)):
                plan.events.append(Event(at, "FEE", source=i, amount=MONTHLY_FEE, description=f"Phí quản lý tài khoản {start:%m/%Y}"))
    plan.events.sort(key=lambda e: (e.at, e.kind, e.source or 0, e.destination or 0))
    return plan


def _ids(connection: Connection, sql: str, params: dict | None = None) -> dict[str, int]:
    return {row[1]: row[0] for row in connection.execute(text(sql), params or {})}


def count_rows(connection: Connection) -> dict[str, int]:
    return {table: connection.execute(text(f"SELECT count(*) FROM {table}")).scalar_one() for table in TABLES}


def seed_bulk(customers: int, months: int, rng_seed: int = 42, now: datetime | None = None) -> dict[str, int]:
    """Insert bulk customers 1..customers that do not exist yet; return the per-table row delta."""
    if customers < 1 or not 1 <= months <= 24:
        raise ValueError("customers must be >= 1 and months between 1 and 24")
    now = now or datetime.now(UTC)
    with engine.begin() as connection:
        before = count_rows(connection)
        existing = {row[0] for row in connection.execute(text("SELECT customer_code FROM customers WHERE customer_code ~ '^KH[0-9]{6}$'"))}
        indices = [i for i in range(1, customers + 1) if customer_code(i) not in existing]
        if indices:
            _insert(connection, build_plan(indices, months, rng_seed, now), now)
        after = count_rows(connection)
    return {table: after[table] - before[table] for table in TABLES} | {"_total": sum(after.values()) - sum(before.values())}


def _insert(connection: Connection, plan: Plan, now: datetime) -> None:
    password_hash = PasswordHash.recommended().hash(settings.seed_customer_password.get_secret_value())
    role_id = connection.execute(text("SELECT id FROM roles WHERE name='CUSTOMER'")).scalar_one()
    reviewer = connection.execute(text("SELECT id FROM users WHERE username='employee'")).scalar_one_or_none()
    by_index = {c["i"]: c for c in plan.customers}

    connection.execute(text(
        "INSERT INTO users(role_id, username, email, password_hash, status, created_at) "
        "VALUES (:role_id, :username, :email, :hash, 'ACTIVE', :created_at)"
    ), [{"role_id": role_id, "username": username(c["i"]), "email": f"{username(c['i'])}@bank.local",
         "hash": password_hash, "created_at": c["joined"]} for c in plan.customers])
    user_ids = _ids(connection, "SELECT id, username FROM users WHERE username ~ '^kh[0-9]{4,}$'")

    connection.execute(text(
        "INSERT INTO customers(user_id, customer_code, full_name, date_of_birth, identity_number, phone, "
        "identity_number_hash, phone_hash, address, kyc_status, kyc_verified_at) "
        "VALUES (:user_id, :code, :name, :dob, :identity, :phone, :identity_hash, :phone_hash, :city, :status, :verified_at)"
    ), [{"user_id": user_ids[username(c["i"])], "code": customer_code(c["i"]), "name": c["name"], "dob": c["dob"],
         "identity": encrypt_field(f"0792{c['i']:08d}"), "phone": encrypt_field(f"091{c['i']:07d}"),
         "identity_hash": blind_index(f"0792{c['i']:08d}", "identity_number"),
         "phone_hash": blind_index(f"091{c['i']:07d}", "phone"), "city": c["city"],
         "status": "PENDING" if c["pending"] else "VERIFIED",
         "verified_at": None if c["pending"] else c["joined"] + timedelta(hours=2)} for c in plan.customers])
    customer_ids = _ids(connection, "SELECT id, customer_code FROM customers WHERE customer_code ~ '^KH[0-9]{6}$'")

    connection.execute(text(
        "INSERT INTO kyc_requests(customer_id, status, submitted_at, reviewed_by, reviewed_at) "
        "VALUES (:customer_id, :status, :submitted_at, :reviewer, :reviewed_at)"
    ), [{"customer_id": customer_ids[customer_code(c["i"])], "status": "PENDING" if c["pending"] else "APPROVED",
         "submitted_at": c["joined"], "reviewer": None if c["pending"] else reviewer,
         "reviewed_at": None if c["pending"] else c["joined"] + timedelta(hours=2)} for c in plan.customers])

    # Simulate the ledger in time order.
    balances = {c["i"]: Decimal("0") for c in plan.customers if not c["pending"]}
    transactions: list[dict] = []
    entries: list[dict] = []
    payments: list[dict] = []
    paid: dict[int, datetime] = {}
    sequence = 0
    # Codes include the first new customer index so a later run that adds customers never collides.
    batch = min(c["i"] for c in plan.customers)
    for event in plan.events:
        if event.source is not None and balances[event.source] < event.amount:
            continue  # the customer could not afford it; the event never happened
        sequence += 1
        code = f"TXN-BULK-{batch:04d}-{sequence:06d}"
        source = by_index.get(event.source)
        destination = by_index.get(event.destination)
        status = "FAILED" if event.fails else "SUCCESS"
        transactions.append({
            "code": code, "kind": event.kind, "status": status,
            "source": account_number(event.source) if event.source else None,
            "destination": account_number(event.destination) if event.destination else None,
            "destination_number": account_number(event.destination) if event.destination and event.kind == "INTERNAL_TRANSFER"
            else (event.external[1] if event.external else None),
            "bank": "OUR_BANK" if event.kind == "INTERNAL_TRANSFER" else (event.external[0] if event.external else None),
            "destination_name": destination["name"] if destination and event.kind == "INTERNAL_TRANSFER"
            else (event.external[2] if event.external else None),
            "amount": event.amount, "description": event.description,
            "failure_reason": "External bank rejected the transfer" if event.fails else None,
            "initiated_by": username((source or destination)["i"]),
            "created_at": event.at, "completed_at": None if event.fails else event.at + timedelta(seconds=30),
        })
        if event.fails:
            continue
        posted = event.at + timedelta(seconds=30)
        if event.source is not None:
            before = balances[event.source]
            balances[event.source] = before - event.amount
            entries.append({"code": code, "account": account_number(event.source), "type": "DEBIT", "amount": event.amount,
                            "before": before, "after": balances[event.source], "at": posted})
        if event.destination is not None:
            before = balances[event.destination]
            balances[event.destination] = before + event.amount
            entries.append({"code": code, "account": account_number(event.destination), "type": "CREDIT",
                            "amount": event.amount, "before": before, "after": balances[event.destination], "at": posted})
        if event.invoice is not None:
            paid[event.invoice] = posted
            payments.append({"code": f"PAY-BULK-{batch:04d}-{sequence:06d}", "invoice": plan.invoices[event.invoice]["code"],
                             "account": account_number(event.source), "transaction": code, "amount": event.amount,
                             "created_at": event.at, "completed_at": posted})

    verified = [c for c in plan.customers if not c["pending"]]
    connection.execute(text(
        "INSERT INTO accounts(customer_id, account_number, account_type, status, currency, balance, created_at) "
        "VALUES (:customer_id, :number, :kind, 'ACTIVE', 'VND', :balance, :created_at)"
    ), [{"customer_id": customer_ids[customer_code(c["i"])], "number": account_number(c["i"]),
         "kind": "SAVINGS" if c["i"] % 7 == 0 else "CHECKING", "balance": balances[c["i"]],
         "created_at": c["joined"]} for c in verified])
    account_ids = _ids(connection, "SELECT id, account_number FROM accounts WHERE account_number ~ '^20[0-9]{8}$'")

    payees = []
    for c in verified:
        rng = random.Random(f"payee:{c['i']}")
        peers = [p for p in verified if p["i"] != c["i"]]
        if peers:
            peer = rng.choice(peers)
            payees.append({"customer_id": customer_ids[customer_code(c["i"])], "nickname": f"Bạn {peer['name'].split()[-1]}",
                           "number": account_number(peer["i"]), "name": peer["name"], "bank": "LOCAL", "internal": True,
                           "linked": account_ids[account_number(peer["i"])], "created_at": c["joined"] + timedelta(days=1)})
        payees.append({"customer_id": customer_ids[customer_code(c["i"])], "nickname": "Tài khoản ngân hàng khác",
                       "number": f"{rng.randint(10**9, 10**10 - 1)}", "name": c["name"], "bank": rng.choice(EXTERNAL_BANKS),
                       "internal": False, "linked": None, "created_at": c["joined"] + timedelta(days=1)})
    connection.execute(text(
        "INSERT INTO payees(customer_id, nickname, account_number, account_name, bank_code, is_internal, linked_account_id, created_at) "
        "VALUES (:customer_id, :nickname, :number, :name, :bank, :internal, :linked, :created_at)"
    ), payees)

    user_by_code = {username(c["i"]): user_ids[username(c["i"])] for c in plan.customers}
    if transactions:
        connection.execute(text(
            "INSERT INTO transactions(transaction_code, transaction_type, status, source_account_id, destination_account_id, "
            "destination_account_number, destination_bank_code, destination_account_name, amount, fee, currency, description, "
            "failure_reason, initiated_by, created_at, completed_at) VALUES (:code, :kind, :status, :source_id, :destination_id, "
            ":destination_number, :bank, :destination_name, :amount, 0, 'VND', :description, :failure_reason, :initiated_by, "
            ":created_at, :completed_at)"
        ), [t | {"source_id": account_ids.get(t["source"]), "destination_id": account_ids.get(t["destination"]),
                 "initiated_by": user_by_code[t["initiated_by"]]} for t in transactions])
    transaction_ids = _ids(connection, "SELECT id, transaction_code FROM transactions WHERE transaction_code LIKE 'TXN-BULK-%'")
    if entries:
        connection.execute(text(
            "INSERT INTO transaction_entries(transaction_id, account_id, entry_type, amount, balance_before, balance_after, created_at) "
            "VALUES (:transaction_id, :account_id, :type, :amount, :before, :after, :at)"
        ), [e | {"transaction_id": transaction_ids[e["code"]], "account_id": account_ids[e["account"]]} for e in entries])

    connection.execute(text(
        "INSERT INTO invoices(customer_id, invoice_code, provider_code, service_type, customer_reference, billing_period, "
        "amount, currency, due_date, status, paid_at) VALUES (:customer_id, :code, :provider, :service, :reference, :period, "
        ":amount, 'VND', :due, :status, :paid_at)"
    ), [{**{k: inv[k] for k in ("code", "provider", "service", "reference", "period", "amount", "due")},
         "customer_id": customer_ids[customer_code(inv["i"])],
         "status": "PAID" if position in paid else ("UNPAID" if inv["due"] >= now.date() - timedelta(days=10) else "OVERDUE"),
         "paid_at": paid.get(position)} for position, inv in enumerate(plan.invoices) if not by_index[inv["i"]]["pending"]])
    invoice_ids = _ids(connection, "SELECT id, invoice_code FROM invoices WHERE invoice_code LIKE 'INV-BULK-%'")
    if payments:
        connection.execute(text(
            "INSERT INTO payments(payment_code, invoice_id, account_id, transaction_id, amount, fee, status, created_at, completed_at) "
            "VALUES (:code, :invoice_id, :account_id, :transaction_id, :amount, 0, 'SUCCESS', :created_at, :completed_at)"
        ), [p | {"invoice_id": invoice_ids[p["invoice"]], "account_id": account_ids[p["account"]],
                 "transaction_id": transaction_ids[p["transaction"]]} for p in payments])

    notifications, audits = [], []
    for c in plan.customers:
        uid = user_ids[username(c["i"])]
        cid = customer_ids[customer_code(c["i"])]
        notifications.append({"user_id": uid, "event": "WELCOME", "title": "Chào mừng",
                              "content": "Hồ sơ đã được tạo, đang chờ duyệt KYC." if c["pending"] else "Tài khoản đã sẵn sàng.",
                              "at": c["joined"]})
        audits.append({"user_id": uid, "action": "CUSTOMER_CREATED", "resource_type": "customers", "resource_id": str(cid),
                       "at": c["joined"]})
        if not c["pending"]:
            notifications.append({"user_id": uid, "event": "KYC_APPROVED", "title": "Kết quả KYC",
                                  "content": "Hồ sơ KYC đã được duyệt.", "at": c["joined"] + timedelta(hours=2)})
            audits.append({"user_id": reviewer, "action": "KYC_APPROVED", "resource_type": "customers",
                           "resource_id": str(cid), "at": c["joined"] + timedelta(hours=2)})
    connection.execute(text(
        "INSERT INTO notifications(user_id, event_type, title, content, created_at) VALUES (:user_id, :event, :title, :content, :at)"
    ), notifications)
    connection.execute(text(
        "INSERT INTO audit_logs(user_id, action, resource_type, resource_id, created_at) "
        "VALUES (:user_id, :action, :resource_type, :resource_id, :at)"
    ), audits)


def print_counts(delta: dict[str, int], totals: dict[str, int]) -> None:
    print(f"{'Bảng':<22}{'Thêm mới':>10}{'Tổng':>10}")
    for table in TABLES:
        print(f"{table:<22}{delta.get(table, 0):>10}{totals[table]:>10}")
    print(f"{'TỔNG':<22}{delta['_total']:>10}{sum(totals.values()):>10}")
    kinds = Counter()
    with engine.connect() as connection:
        for kind, n in connection.execute(text(
            "SELECT transaction_type, count(*) FROM transactions WHERE transaction_code LIKE 'TXN-BULK-%' GROUP BY 1 ORDER BY 1"
        )):
            kinds[kind] = n
    if kinds:
        print("Giao dịch bulk theo loại: " + ", ".join(f"{k}={v}" for k, v in sorted(kinds.items())))
