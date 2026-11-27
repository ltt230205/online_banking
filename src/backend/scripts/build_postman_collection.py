"""Build a repeatable Postman collection for all implemented HTTP endpoints."""

import json
import re
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
OUTPUT = REPO_ROOT / "docs" / "postman"


def build() -> dict:
    folders: list[dict] = []

    def folder(name):
        result = {"name": name, "item": []}
        folders.append(result)
        return result["item"]

    def add(items, name, method, path, status=200, *, token="customer_token", body=None, form=None, checks="", error=None, pre="",
            binary=None, upload=None, html=False):
        request = {
            "method": method, "url": path if path.startswith("{{mailpit_url}}") else "{{base_url}}" + path,
            "header": [{"key": "Accept", "value": "application/json"}],
            "auth": {"type": "bearer", "bearer": [{"key": "token", "value": "{{" + token + "}}", "type": "string"}]} if token else {"type": "noauth"},
        }
        if body is not None:
            raw = json.dumps(body, ensure_ascii=False, indent=2)
            for key in ("source_account_id", "destination_account_id", "invoice_id"):
                raw = raw.replace('"{{' + key + '}}"', '{{' + key + '}}')
            request["header"].append({"key": "Content-Type", "value": "application/json"})
            request["body"] = {"mode": "raw", "raw": raw, "options": {"raw": {"language": "json"}}}
        if form:
            request["body"] = {"mode": "urlencoded", "urlencoded": [{"key": k, "value": v, "type": "text"} for k, v in form.items()]}
        if upload:  # (form key, file path relative to the repo root, where Newman runs)
            request["body"] = {"mode": "formdata", "formdata": [{"key": upload[0], "type": "file", "src": upload[1]}]}
        script = f'pm.test("HTTP {status}", () => pm.response.to.have.status({status}));\n'
        if html:
            script += 'pm.test("HTML dashboard",()=>{pm.expect(pm.response.headers.get("Content-Type")).to.include("text/html");pm.expect(pm.response.text()).to.include(\'id="login-form"\');});\n' + checks
        elif binary:  # downloadable file: check type and attachment header, no JSON parsing
            script += (f'pm.test("Content-Type {binary}", () => pm.expect(pm.response.headers.get("Content-Type")).to.include("{binary}"));\n'
                       'pm.test("Attachment download", () => pm.expect(pm.response.headers.get("Content-Disposition")).to.include("filename"));\n'
                       + checks)
        elif status != 204:
            script += f"if (pm.response.code === {status}) {{\nconst data = pm.response.json();\n"
            if error:
                script += f'pm.test("Error {error}", () => pm.expect(data.error.code).to.eql("{error}"));\n'
            script += checks + "\n}"
        else:
            script += 'pm.test("Empty response", () => pm.expect(pm.response.text()).to.eql(""));'
        events = [{"listen": "test", "script": {"type": "text/javascript", "exec": script.splitlines()}}]
        if pre:
            events.insert(0, {"listen": "prerequest", "script": {"type": "text/javascript", "exec": pre.splitlines()}})
        items.append({"name": name, "request": request, "event": events})

    def login(items, name, username, password, save, form=False):
        credentials = {"username": "{{" + username + "}}", "password": "{{" + password + "}}"}
        add(items, name, "POST", "/api/v1/auth/token" if form else "/api/v1/auth/login", token=None,
            body=None if form else credentials, form=credentials if form else None,
            checks=f'''pm.test("Bearer access token", () => {{ pm.expect(data.token_type).to.eql("bearer"); pm.expect(data.access_token).to.be.a("string").and.not.empty; }});
pm.variables.set("{save}", data.access_token);''')

    def transfer_body(amount="100000", bank="LOCAL", destination="{{destination_account_number}}"):
        return {"source_account_id": "{{source_account_id}}", "destination_account_number": destination,
                "bank_code": bank, "amount": amount, "description": "Postman run {{run_id}}"}

    initialize = '''const run = String(Date.now()) + String(Math.floor(Math.random() * 1000)).padStart(3, "0");
pm.variables.set("run_id", run);
pm.variables.set("registered_username", "pm_customer_" + run);
pm.variables.set("registered_password", "Demo@1234");
pm.variables.set("employee_new_username", "pm_employee_" + run);
pm.variables.set("invalid_token", "invalid.jwt.token");'''

    system = folder("01 System and authentication")
    add(system, "01 Root", "GET", "/", token=None, pre=initialize,
        checks='pm.test("Root contract", () => { pm.expect(data.docs).to.eql("/docs"); pm.expect(data.openapi).to.eql("/openapi.json"); });')
    add(system, "02 Health", "GET", "/health", token=None,
        checks='pm.test("Database connected", () => { pm.expect(data.status).to.eql("ok"); pm.expect(data.database).to.eql("connected"); });')
    login(system, "03 Login admin JSON", "admin_username", "admin_password", "admin_token")
    login(system, "04 Login employee JSON", "employee_username", "employee_password", "employee_token")
    login(system, "05 Login customer JSON", "customer_username", "customer_password", "customer_token")
    login(system, "06 OAuth2 form token", "customer_username", "customer_password", "customer_token", form=True)
    add(system, "07 Current session", "GET", "/api/v1/auth/me", checks='''pm.test("Current customer role and no secrets", () => {
pm.expect(data.username).to.eql(pm.variables.get("customer_username")); pm.expect(data.role_name).to.eql("CUSTOMER");
pm.expect(data).not.to.have.property("password"); pm.expect(data).not.to.have.property("password_hash"); });''')
    add(system, "08 Wrong password", "POST", "/api/v1/auth/login", 401, token=None,
        body={"username": "{{customer_username}}", "password": "DefinitelyWrong@123"}, error="INVALID_CREDENTIALS")
    add(system, "09 Missing authentication", "GET", "/api/v1/accounts", 401, token=None, error="AUTHENTICATION_REQUIRED")
    add(system, "10 Invalid JWT", "GET", "/api/v1/auth/me", 401, token="invalid_token", error="INVALID_TOKEN")

    accounts = folder("02 Accounts and ownership")
    add(accounts, "11 Customer profile", "GET", "/api/v1/customers/me", checks='''pm.test("Verified KYC and masked identity", () => {
pm.expect(data.kyc_status).to.eql("VERIFIED"); pm.expect(data.identity_number).to.match(/^\\*+/); });''')
    add(accounts, "12 Customer accounts", "GET", "/api/v1/accounts", checks='''const source = data.find(a => a.account_number === pm.variables.get("source_account_number"));
pm.test("Source account available", () => { pm.expect(source).to.be.an("object"); pm.expect(source.status).to.eql("ACTIVE"); });
if(source) { pm.variables.set("source_account_id", source.id); pm.variables.set("source_before", Number(source.balance)); }
pm.variables.set("total_before", data.reduce((sum,a) => sum+Number(a.balance),0));''')
    add(accounts, "13 Account detail", "GET", "/api/v1/accounts/{{source_account_id}}", checks='pm.test("Correct account", () => pm.expect(data.account_number).to.eql(pm.variables.get("source_account_number")));')
    add(accounts, "14 Source balance before", "GET", "/api/v1/accounts/{{source_account_id}}/balance", checks='pm.test("Balance matches account", () => pm.expect(Number(data.balance)).to.eql(Number(pm.variables.get("source_before"))));')
    add(accounts, "15 Admin accounts", "GET", "/api/v1/admin/accounts?q={{destination_account_number}}", token="admin_token", checks='''const target=data.items.find(a=>a.account_number===pm.variables.get("destination_account_number"));
pm.test("Paged response with total",()=>pm.expect(data.total).to.be.a("number"));
pm.test("Destination exists",()=>pm.expect(target).to.be.an("object"));
if(target) { pm.variables.set("destination_account_id",target.id); pm.variables.set("destination_before",Number(target.balance)); }''')
    add(accounts, "16 Other customer account forbidden", "GET", "/api/v1/accounts/{{destination_account_id}}", 403, error="PERMISSION_DENIED")
    add(accounts, "17 Unknown account", "GET", "/api/v1/accounts/999999999", 404, error="ACCOUNT_NOT_FOUND")
    add(accounts, "18 Reversed statement dates", "GET", "/api/v1/accounts/{{source_account_id}}/statement?from_date=2026-11-27T00:00:00Z&to_date=2026-11-26T00:00:00Z", 422, error="INVALID_DATE_RANGE")

    kyc = folder("03 Registration KYC and staff permissions")
    registration = {"username": "{{registered_username}}", "password": "{{registered_password}}", "email": "pm_{{run_id}}@example.com",
                    "phone": "09{{run_id}}", "full_name": "Postman Test Customer", "date_of_birth": "2000-01-01",
                    "identity_number": "PM{{run_id}}", "address": "Ha Noi"}
    add(kyc, "19 Register customer", "POST", "/api/v1/auth/register", 201, token=None, body=registration,
        checks='pm.test("New KYC pending",()=>pm.expect(data.kyc_status).to.eql("PENDING")); pm.variables.set("registered_customer_id",data.customer_id);')
    add(kyc, "20 Duplicate registration", "POST", "/api/v1/auth/register", 409, token=None, body=registration, error="USER_ALREADY_EXISTS")
    login(kyc, "21 Login pending customer", "registered_username", "registered_password", "pending_token")
    add(kyc, "22 KYC blocks transfer", "POST", "/api/v1/transfers", 403, token="pending_token", body=transfer_body("1000"), error="KYC_NOT_VERIFIED")
    add(kyc, "23 List pending customers", "GET", "/api/v1/admin/customers?kyc_status=PENDING&page_size=100", token="admin_token",
        checks='pm.test("Pending filter",()=>{pm.expect(data.items).to.be.an("array"); pm.expect(data.items.every(c=>c.kyc_status==="PENDING")).to.eql(true);});')
    add(kyc, "24 Reject KYC requires reason", "PUT", "/api/v1/admin/customers/{{registered_customer_id}}/kyc", 422,
        token="employee_token", body={"status": "REJECTED"}, error="REJECTION_REASON_REQUIRED")
    add(kyc, "25 Employee verifies KYC", "PUT", "/api/v1/admin/customers/{{registered_customer_id}}/kyc", token="employee_token", body={"status": "VERIFIED"},
        checks='pm.test("KYC verified",()=>{pm.expect(data.kyc_status).to.eql("VERIFIED"); pm.expect(data.kyc_verified_at).to.be.a("string");});')
    add(kyc, "26 Customer cannot list users", "GET", "/api/v1/admin/users", 403, error="PERMISSION_DENIED")
    add(kyc, "27 Employee cannot list users", "GET", "/api/v1/admin/users", 403, token="employee_token", error="PERMISSION_DENIED")
    add(kyc, "28 Create employee", "POST", "/api/v1/admin/employees", 201, token="admin_token",
        body={"username": "{{employee_new_username}}", "password": "Employee@1234", "email": "staff_{{run_id}}@example.com"},
        checks='pm.test("Employee created",()=>{pm.expect(data.username).to.eql(pm.variables.get("employee_new_username"));pm.expect(data.status).to.eql("ACTIVE");pm.expect(data).not.to.have.property("password_hash");});')
    add(kyc, "29 Admin users", "GET", "/api/v1/admin/users?page_size=100", token="admin_token",
        checks='pm.test("Users exclude secrets",()=>{pm.expect(data.items).to.be.an("array").and.not.empty;pm.expect(data.items.every(u=>!("password_hash" in u))).to.eql(true);});')
    add(kyc, "30 Employee can read accounts", "GET", "/api/v1/admin/accounts", token="employee_token", checks='pm.test("Accounts returned",()=>{pm.expect(data.items).to.be.an("array").and.not.empty;pm.expect(data.total).to.be.at.least(data.items.length);});')
    add(kyc, "31 Admin report baseline", "GET", "/api/v1/admin/reports/transactions", token="admin_token",
        checks='pm.variables.set("success_before",data.successful_transactions);')

    payees = folder("04 Payees")
    add(payees, "32 List payees", "GET", "/api/v1/payees", checks='pm.test("Payee list",()=>pm.expect(data).to.be.an("array"));')
    payee = {"name": "Postman recipient", "bank_name": "DEMO", "account_number": "99{{run_id}}", "nickname": "Postman {{run_id}}"}
    add(payees, "33 Add payee", "POST", "/api/v1/payees", 201, body=payee,
        checks='pm.variables.set("payee_id",data.id); pm.test("New payee",()=>pm.expect(data.account_number).to.eql("99"+pm.variables.get("run_id")));')
    add(payees, "34 Duplicate payee", "POST", "/api/v1/payees", 409, body=payee, error="PAYEE_ALREADY_EXISTS")

    transfers = folder("05 Transfers and OTP")
    add(transfers, "35 Negative amount", "POST", "/api/v1/transfers", 422, body=transfer_body("-1"), error="VALIDATION_ERROR")
    add(transfers, "36 Insufficient balance", "POST", "/api/v1/transfers", 409, body=transfer_body("9999999999999"), error="INSUFFICIENT_BALANCE")
    add(transfers, "37 Same account transfer", "POST", "/api/v1/transfers", 422, body=transfer_body("1000", destination="{{source_account_number}}"), error="SAME_ACCOUNT_TRANSFER")
    add(transfers, "38 Create internal transfer", "POST", "/api/v1/transfers", 201, body=transfer_body(), checks='''pm.test("Transfer pending and OTP",()=>{pm.expect(data.status).to.eql("PENDING");pm.expect(data.development_otp).to.match(/^[0-9]{6}$/);});
pm.variables.set("transfer_id",data.transaction_id);pm.variables.set("transfer_otp",data.development_otp);
pm.variables.set("wrong_transfer_otp",data.development_otp==="000000"?"111111":"000000");''')
    add(transfers, "39 Pending transfer leaves balance unchanged", "GET", "/api/v1/accounts/{{source_account_id}}/balance",
        checks='pm.test("No debit before OTP",()=>pm.expect(Number(data.balance)).to.eql(Number(pm.variables.get("source_before"))));')
    add(transfers, "40 Malformed OTP", "POST", "/api/v1/transfers/{{transfer_id}}/verify-otp", 422, body={"otp": "123"}, error="VALIDATION_ERROR")
    add(transfers, "41 Incorrect transfer OTP", "POST", "/api/v1/transfers/{{transfer_id}}/verify-otp", 400, body={"otp": "{{wrong_transfer_otp}}"}, error="INVALID_OTP")
    add(transfers, "42 Verify internal transfer", "POST", "/api/v1/transfers/{{transfer_id}}/verify-otp", body={"otp": "{{transfer_otp}}"},
        checks='pm.test("Internal transfer success",()=>{pm.expect(data.status).to.eql("SUCCESS");pm.expect(data.transaction_type).to.eql("INTERNAL_TRANSFER");pm.expect(Number(data.amount)).to.eql(100000);});pm.variables.set("transfer_code",data.transaction_code);')
    add(transfers, "43 Repeat transfer confirmation", "POST", "/api/v1/transfers/{{transfer_id}}/verify-otp", 409, body={"otp": "{{transfer_otp}}"}, error="TRANSACTION_ALREADY_COMPLETED")
    add(transfers, "44 Internal source balance", "GET", "/api/v1/accounts/{{source_account_id}}/balance",
        checks='pm.test("Debited exactly once",()=>pm.expect(Number(data.balance)).to.eql(Number(pm.variables.get("source_before"))-100000));')
    add(transfers, "45 Internal destination balance", "GET", "/api/v1/accounts/{{destination_account_id}}/balance", token="admin_token",
        checks='pm.test("Destination credited",()=>pm.expect(Number(data.balance)).to.eql(Number(pm.variables.get("destination_before"))+100000));')
    add(transfers, "46 Create interbank mock transfer", "POST", "/api/v1/transfers", 201, body=transfer_body("50000", "DEMO_EXTERNAL", "9900990011"),
        checks='pm.test("Interbank OTP",()=>pm.expect(data.development_otp).to.match(/^[0-9]{6}$/));pm.variables.set("interbank_id",data.transaction_id);pm.variables.set("interbank_otp",data.development_otp);')
    add(transfers, "47 Verify interbank mock", "POST", "/api/v1/transfers/{{interbank_id}}/verify-otp", body={"otp": "{{interbank_otp}}"},
        checks='pm.test("Interbank success",()=>{pm.expect(data.status).to.eql("SUCCESS");pm.expect(data.transaction_type).to.eql("INTERBANK_TRANSFER");pm.expect(data.destination_account_id).to.eql(null);});')
    add(transfers, "48 Source balance after transfers", "GET", "/api/v1/accounts/{{source_account_id}}/balance",
        checks='pm.test("Total transfer debit",()=>pm.expect(Number(data.balance)).to.eql(Number(pm.variables.get("source_before"))-150000));')

    payments = folder("06 Invoices and payment")
    add(payments, "49 List invoices", "GET", "/api/v1/invoices?status=UNPAID&page_size=100", checks='''const code=pm.variables.get("invoice_code");const bill=data.items.find(i=>i.status==="UNPAID"&&(!code||i.invoice_code===code));
pm.test("Unpaid test invoice available",()=>pm.expect(bill).to.be.an("object"));
if(bill){pm.variables.set("invoice_id",bill.id);pm.variables.set("invoice_amount",Number(bill.amount));}''')
    add(payments, "50 Invoice detail", "GET", "/api/v1/invoices/{{invoice_id}}", checks='pm.test("Invoice unpaid",()=>pm.expect(data.status).to.eql("UNPAID"));')
    add(payments, "51 Create payment", "POST", "/api/v1/payments", 201, body={"invoice_id": "{{invoice_id}}", "account_id": "{{source_account_id}}"}, checks='''pm.test("Payment pending and OTP",()=>{pm.expect(data.status).to.eql("PENDING");pm.expect(data.development_otp).to.match(/^[0-9]{6}$/);});
pm.variables.set("payment_id",data.payment_id);pm.variables.set("payment_otp",data.development_otp);pm.variables.set("wrong_payment_otp",data.development_otp==="000000"?"111111":"000000");''')
    add(payments, "52 Pending payment leaves balance unchanged", "GET", "/api/v1/accounts/{{source_account_id}}/balance",
        checks='pm.test("No debit before payment OTP",()=>pm.expect(Number(data.balance)).to.eql(Number(pm.variables.get("source_before"))-150000));')
    add(payments, "53 Incorrect payment OTP", "POST", "/api/v1/payments/{{payment_id}}/verify-otp", 400, body={"otp": "{{wrong_payment_otp}}"}, error="INVALID_OTP")
    add(payments, "54 Verify payment", "POST", "/api/v1/payments/{{payment_id}}/verify-otp", body={"otp": "{{payment_otp}}"},
        checks='pm.test("Payment success and amount",()=>{pm.expect(data.status).to.eql("SUCCESS");pm.expect(Number(data.amount)).to.eql(Number(pm.variables.get("invoice_amount")));});')
    add(payments, "55 Invoice now paid", "GET", "/api/v1/invoices/{{invoice_id}}", checks='pm.test("Invoice paid",()=>{pm.expect(data.status).to.eql("PAID");pm.expect(data.paid_at).to.be.a("string");});')
    add(payments, "56 Repeat payment confirmation", "POST", "/api/v1/payments/{{payment_id}}/verify-otp", 409, body={"otp": "{{payment_otp}}"}, error="PAYMENT_ALREADY_COMPLETED")
    add(payments, "57 Pay paid invoice again", "POST", "/api/v1/payments", 409, body={"invoice_id": "{{invoice_id}}", "account_id": "{{source_account_id}}"}, error="INVOICE_ALREADY_PAID")
    add(payments, "58 Final source balance", "GET", "/api/v1/accounts/{{source_account_id}}/balance",
        checks='pm.test("Exact final debit",()=>pm.expect(Number(data.balance)).to.eql(Number(pm.variables.get("source_before"))-150000-Number(pm.variables.get("invoice_amount"))));')
    add(payments, "59 Final destination balance", "GET", "/api/v1/accounts/{{destination_account_id}}/balance", token="admin_token",
        checks='pm.test("Only internal transfer credited",()=>pm.expect(Number(data.balance)).to.eql(Number(pm.variables.get("destination_before"))+100000));')

    reports = folder("07 Statements reports audit and cleanup")
    add(reports, "60 Filtered transaction history", "GET", "/api/v1/transactions?type=INTERNAL_TRANSFER&status=SUCCESS&page=1&page_size=100", checks='''pm.test("Filter and paging",()=>{pm.expect(data.page).to.eql(1);pm.expect(data.items.every(t=>t.status==="SUCCESS"&&t.transaction_type==="INTERNAL_TRANSFER")).to.eql(true);
pm.expect(data.items.some(t=>t.transaction_code===pm.variables.get("transfer_code"))).to.eql(true);});''')
    add(reports, "61 Account statement", "GET", "/api/v1/accounts/{{source_account_id}}/statement", checks='''pm.test("Statement records debit",()=>{const row=data.transactions.find(t=>t.transaction_code===pm.variables.get("transfer_code"));pm.expect(row).to.be.an("object");pm.expect(Number(row.debit)).to.eql(100000);});
pm.test("Statement closing balance",()=>pm.expect(Number(data.closing_balance)).to.eql(Number(pm.variables.get("source_before"))-150000-Number(pm.variables.get("invoice_amount"))));''')
    add(reports, "62 Personal summary", "GET", "/api/v1/reports/me/summary", checks='pm.test("Summary total balance",()=>pm.expect(Number(data.total_balance)).to.eql(Number(pm.variables.get("total_before"))-150000-Number(pm.variables.get("invoice_amount"))));')
    add(reports, "63 Expenses by category", "GET", "/api/v1/reports/me/expenses-by-category", checks='pm.test("Expense categories",()=>{pm.expect(data).to.be.an("array");pm.expect(data.some(c=>c.category==="BILL_PAYMENT"&&Number(c.amount)>0)).to.eql(true);});')
    add(reports, "64 Monthly expenses", "GET", "/api/v1/reports/me/monthly-expenses", checks='pm.test("Monthly totals",()=>{pm.expect(data).to.be.an("array").and.not.empty;pm.expect(data.every(m=>/^[0-9]{4}-[0-9]{2}$/.test(m.month)&&Number(m.amount)>0)).to.eql(true);});')
    add(reports, "65 Delete test payee", "DELETE", "/api/v1/payees/{{payee_id}}", 204)
    add(reports, "66 Deleted payee absent", "GET", "/api/v1/payees", checks='pm.test("Payee removed",()=>pm.expect(data.some(p=>p.id===Number(pm.variables.get("payee_id")))).to.eql(false));')
    add(reports, "67 Delete payee again", "DELETE", "/api/v1/payees/{{payee_id}}", 404, error="PAYEE_NOT_FOUND")
    add(reports, "68 Admin transaction report", "GET", "/api/v1/admin/reports/transactions", token="admin_token",
        checks='pm.test("Three new successful transactions",()=>pm.expect(data.successful_transactions).to.eql(Number(pm.variables.get("success_before"))+3));')
    add(reports, "69 Audit events", "GET", "/api/v1/admin/audit-logs?page_size=100", token="admin_token", checks='''pm.test("Audit financial actions and deletion",()=>{
for(const [action,key] of [["TRANSFER_SUCCESS","transfer_id"],["PAYMENT_SUCCESS","payment_id"],["PAYEE_DELETED","payee_id"]]) {
pm.expect(data.some(a=>a.action===action&&String(a.resource_id)===String(pm.variables.get(key)))).to.eql(true,action);}
});''')

    reference = folder("08 Catalogs and security headers")
    add(reference, "70 Catalogs", "GET", "/api/v1/catalogs", checks='''pm.test("Reference data",()=>{const ours=data.banks.find(b=>b.code==="OUR_BANK");
pm.expect(ours.internal).to.eql(true);pm.expect(data.invoice_providers).to.be.an("array").and.not.empty;
pm.expect(data.transaction_types).to.include("BILL_PAYMENT");});
pm.test("Security headers and request id",()=>{pm.expect(pm.response.headers.get("X-Content-Type-Options")).to.eql("nosniff");
pm.expect(pm.response.headers.get("X-Frame-Options")).to.eql("DENY");pm.expect(pm.response.headers.get("X-Request-ID")).to.be.a("string").and.not.empty;});''')
    add(reference, "71 Catalogs require login", "GET", "/api/v1/catalogs", 401, token=None, error="AUTHENTICATION_REQUIRED")

    documents = folder("09 Documents and exports")
    add(documents, "72 Statement PDF export", "GET", "/api/v1/accounts/{{source_account_id}}/statement/export?format=pdf", binary="application/pdf",
        checks='pm.test("PDF signature",()=>pm.expect(pm.response.text().startsWith("%PDF")).to.eql(true));')
    add(documents, "73 Payment receipt PDF", "GET", "/api/v1/payments/{{payment_id}}/receipt", binary="application/pdf")
    add(documents, "74 Admin report XLSX", "GET", "/api/v1/admin/reports/transactions?format=xlsx", token="admin_token",
        binary="spreadsheetml.sheet")
    add(documents, "75 Statement export forbidden for staff", "GET", "/api/v1/accounts/{{source_account_id}}/statement/export?format=pdf", 403,
        token="employee_token", error="PERMISSION_DENIED")

    lists = folder("10 Search, export and invoice administration")
    add(lists, "76 Search transactions by code", "GET", "/api/v1/transactions?q={{transfer_code}}&sort=-amount",
        checks='pm.test("Exactly the transfer",()=>{pm.expect(data.total).to.eql(1);pm.expect(data.items[0].transaction_code).to.eql(pm.variables.get("transfer_code"));});')
    add(lists, "77 Sort outside whitelist", "GET", "/api/v1/transactions?sort=password_hash", 422, error="INVALID_QUERY")
    add(lists, "78 Transactions CSV export", "GET", "/api/v1/transactions?format=csv&type=INTERNAL_TRANSFER", binary="text/csv",
        # pm.response.text() drops the BOM, so check the raw bytes EF BB BF.
        checks='pm.test("UTF-8 BOM",()=>{const b=pm.response.stream;pm.expect([b[0],b[1],b[2]]).to.eql([0xEF,0xBB,0xBF]);});')
    add(lists, "79 Customers XLSX export", "GET", "/api/v1/admin/customers?format=xlsx&q=CUS0000", token="employee_token",
        binary="spreadsheetml.sheet")
    add(lists, "80 Customer list masks identity", "GET", "/api/v1/admin/customers?q=CUS000001", token="admin_token",
        checks='pm.test("Masked identity and phone",()=>{const c=data.items[0];pm.expect(c.identity_number).to.match(/^\\*+.{4}$/);pm.expect(c.phone).to.match(/^\\*+.{3}$/);});')
    invoice_body = {"customer_code": "CUS000020", "invoice_code": "INV-PM-NEW-{{run_id}}", "provider_code": "EVN",
                    "service_type": "ELECTRICITY", "customer_reference": "PM{{run_id}}", "billing_period": "2026-12",
                    "amount": "123000", "due_date": "2026-12-31"}
    add(lists, "81 Employee creates invoice", "POST", "/api/v1/admin/invoices", 201, token="employee_token", body=invoice_body,
        checks='pm.test("Unpaid invoice created",()=>{pm.expect(data.status).to.eql("UNPAID");pm.expect(data.invoice_code).to.eql("INV-PM-NEW-"+pm.variables.get("run_id"));});')
    add(lists, "82 Duplicate invoice code", "POST", "/api/v1/admin/invoices", 409, token="admin_token", body=invoice_body,
        error="INVOICE_CODE_EXISTS")
    add(lists, "83 Import sample file (dry run)", "POST", "/api/v1/admin/invoices/import?dry_run=true", token="admin_token",
        upload=("file", "docs/templates/invoice_import_sample.csv"),
        checks='pm.test("Rows validated, nothing saved",()=>{pm.expect(data.dry_run).to.eql(true);pm.expect(data.total_rows).to.eql(4);pm.expect(data.created).to.eql(0);pm.expect(data.rows.length).to.eql(4);});')

    # Uses the customer registered in folder 03 so seed passwords never change.
    security = folder("11 Password reset, change and 2FA")
    neutral = 'pm.test("Neutral message",()=>pm.expect(data.message).to.include("If the e-mail"));'
    add(security, "84 Forgot password unknown e-mail", "POST", "/api/v1/auth/forgot-password", token=None,
        body={"email": "nobody_{{run_id}}@example.com"}, checks=neutral)
    add(security, "85 Forgot password registered user", "POST", "/api/v1/auth/forgot-password", token=None,
        body={"email": "pm_{{run_id}}@example.com"}, checks=neutral)
    # Read the real e-mail from Mailpit (local SMTP sink); wait briefly in case delivery is queued.
    wait = "setTimeout(() => {}, 1500);"
    add(security, "86 Find reset e-mail in Mailpit", "GET", "{{mailpit_url}}/api/v1/search?query=to:pm_{{run_id}}@example.com", token=None,
        pre=wait, checks='pm.test("Reset e-mail delivered",()=>pm.expect(data.messages.length).to.be.above(0));if(data.messages.length){pm.variables.set("mail_id",data.messages[0].ID);}')
    add(security, "87 Read reset token from e-mail", "GET", "{{mailpit_url}}/api/v1/message/{{mail_id}}", token=None,
        checks='''const m=(data.Text||"").match(/\\n\\n(\\S{40,})\\n\\n/);pm.test("Token in e-mail",()=>pm.expect(m).to.not.eql(null));if(m){pm.variables.set("reset_token",m[1]);}''')
    add(security, "88 Reset with invalid token", "POST", "/api/v1/auth/reset-password", 400, token=None,
        body={"token": "invalid-token-invalid-token-{{run_id}}", "new_password": "Reset@1234"}, error="INVALID_RESET_TOKEN")
    add(security, "89 Reset password with e-mailed token", "POST", "/api/v1/auth/reset-password", token=None,
        body={"token": "{{reset_token}}", "new_password": "Reset@1234"}, pre=wait,
        checks='pm.test("Password reset",()=>pm.expect(data.message).to.include("reset"));pm.variables.set("registered_password","Reset@1234");')
    add(security, "90 Old token revoked after reset", "GET", "/api/v1/auth/me", 401, token="pending_token", error="TOKEN_REVOKED")
    login(security, "91 Login with new password", "registered_username", "registered_password", "pending_token")
    add(security, "92 Change password", "POST", "/api/v1/auth/change-password", token="pending_token",
        body={"current_password": "Reset@1234", "new_password": "Changed@1234"}, pre=wait,
        checks='pm.test("Fresh token",()=>pm.expect(data.access_token).to.be.a("string"));pm.variables.set("pending_token",data.access_token);pm.variables.set("registered_password","Changed@1234");')
    add(security, "93 Enable 2FA", "PUT", "/api/v1/auth/2fa", token="pending_token", body={"enabled": True, "password": "Changed@1234"},
        checks='pm.test("2FA on",()=>pm.expect(data.two_factor_enabled).to.eql(true));')
    add(security, "94 Login asks for second factor", "POST", "/api/v1/auth/login", token=None,
        body={"username": "{{registered_username}}", "password": "{{registered_password}}"},
        checks='pm.test("Challenge issued",()=>{pm.expect(data.access_token).to.eql(null);pm.expect(data.two_factor_required).to.eql(true);});pm.variables.set("challenge_id",data.challenge_id);pm.variables.set("login_otp",data.development_otp);')
    add(security, "95 Verify login OTP", "POST", "/api/v1/auth/login/2fa", token=None,
        body={"challenge_id": "{{challenge_id}}", "otp": "{{login_otp}}"},
        checks='pm.test("Token after 2FA",()=>pm.expect(data.access_token).to.be.a("string"));pm.variables.set("pending_token",data.access_token);')
    add(security, "96 Disable 2FA", "PUT", "/api/v1/auth/2fa", token="pending_token", body={"enabled": False, "password": "Changed@1234"},
        checks='pm.test("2FA off",()=>pm.expect(data.two_factor_enabled).to.eql(false));')

    # Folder 12 needs the RQ worker (docker compose up -d worker) for the export job.
    inbox = folder("12 Notifications and background jobs")
    add(inbox, "97 Notification inbox", "GET", "/api/v1/notifications/me?page_size=5",
        checks='pm.test("Inbox with counter",()=>{pm.expect(data.items).to.be.an("array").and.not.empty;pm.expect(data.unread_count).to.be.a("number");});'
               'pm.variables.set("notification_id",data.items[0].id);')
    add(inbox, "98 Mark notification read", "POST", "/api/v1/notifications/{{notification_id}}/read",
        checks='pm.test("Read",()=>{pm.expect(data.is_read).to.eql(true);pm.expect(data.read_at).to.be.a("string");});')
    add(inbox, "99 Other user's notification", "POST", "/api/v1/notifications/{{notification_id}}/read", 404,
        token="employee_token", error="NOTIFICATION_NOT_FOUND")
    add(inbox, "100 Mark all read", "POST", "/api/v1/notifications/read-all",
        checks='pm.test("Nothing unread",()=>pm.expect(data.unread_count).to.eql(0));')
    add(inbox, "101 Queue transaction export", "POST", "/api/v1/jobs", 202,
        body={"kind": "transactions_export", "format": "csv", "filters": {"type": "INTERNAL_TRANSFER"}},
        checks='pm.test("Job queued",()=>pm.expect(data.job_id).to.be.a("string"));pm.variables.set("job_id",data.job_id);')
    add(inbox, "102 Job finished", "GET", "/api/v1/jobs/{{job_id}}", pre="setTimeout(() => {}, 4000);",
        checks='pm.test("Finished with rows",()=>{pm.expect(data.status).to.eql("finished");pm.expect(data.rows).to.be.above(0);});')
    add(inbox, "103 Download job file", "GET", "/api/v1/jobs/{{job_id}}?download=true", binary="text/csv")
    add(inbox, "104 Job hidden from other users", "GET", "/api/v1/jobs/{{job_id}}", 404, token="employee_token", error="JOB_NOT_FOUND")

    dashboard = folder("13 Dashboard")
    add(dashboard, "105 Dashboard HTML", "GET", "/dashboard", token=None, html=True,
        checks='pm.test("Dashboard CSP",()=>{const csp=pm.response.headers.get("Content-Security-Policy");pm.expect(csp).to.include("cdn.jsdelivr.net");pm.expect(csp).not.to.include("unsafe-inline");});')
    staff_checks = 'pm.test("Staff aggregates",()=>{pm.expect(data.summary.total_transactions).to.be.a("number");pm.expect(data.pending_kyc_count).to.be.at.least(0);pm.expect(data.breakdown).to.be.an("array");pm.expect(data.monthly).to.be.an("array");});'
    add(dashboard, "106 Admin dashboard", "GET", "/api/v1/reports/staff/dashboard", token="admin_token", checks=staff_checks)
    add(dashboard, "107 Employee dashboard", "GET", "/api/v1/reports/staff/dashboard", token="employee_token", checks=staff_checks)
    add(dashboard, "108 Customer cannot read staff dashboard", "GET", "/api/v1/reports/staff/dashboard", 403, error="PERMISSION_DENIED")
    add(dashboard, "109 Staff dashboard requires login", "GET", "/api/v1/reports/staff/dashboard", 401, token=None, error="AUTHENTICATION_REQUIRED")

    collection = {
        "info": {"name": "Online Banking — API regression", "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json",
                 "description": "Run folders in order. Covers every implemented operation plus negative cases and exact balance checks. Creates demo users, employee, transfers and invoice payment. Use scripts/run_postman_tests.py to prepare a fresh invoice and local environment. Tokens/OTP use run-local variables."},
        "item": folders,
    }
    environment = {"name": "Online Banking local", "values": [
        {"key": key, "value": value, "enabled": True, "type": "secret" if "password" in key else "default"}
        for key, value in {
            "base_url": "http://127.0.0.1:8000", "admin_username": "admin", "admin_password": "Admin@123",
            "employee_username": "employee", "employee_password": "Employee@123", "customer_username": "customer1", "customer_password": "Customer@123",
            "source_account_number": "1000000001", "destination_account_number": "1000000002", "invoice_code": "",
            "mailpit_url": "http://127.0.0.1:8025",
        }.items()
    ], "_postman_variable_scope": "environment"}
    OUTPUT.mkdir(exist_ok=True)
    (OUTPUT / "online_banking.postman_collection.json").write_text(json.dumps(collection, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (OUTPUT / "online_banking.local.postman_environment.json").write_text(json.dumps(environment, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return collection


def normalize(path: str) -> str:
    path = path.removeprefix("{{base_url}}").split("?")[0]
    path = re.sub(r"\{\{[^}]+\}\}", "{id}", path)
    return re.sub(r"\{[^}]+\}", "{id}", path)


if __name__ == "__main__":
    from app.main import app

    collection = build()
    expected = {(method.upper(), normalize(path)) for path, methods in app.openapi()["paths"].items()
                for method in methods if method in {"get", "post", "put", "delete", "patch"}}
    expected.add(("POST", "/api/v1/auth/token"))
    covered = {(item["request"]["method"], normalize(item["request"]["url"]))
               for group in collection["item"] for item in group["item"]}
    if expected - covered:
        raise SystemExit(f"Missing operations: {expected - covered}")
    print(f"Built {sum(len(group['item']) for group in collection['item'])} requests covering {len(expected)} operations.")
