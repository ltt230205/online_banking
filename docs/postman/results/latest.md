# Kết quả kiểm thử Postman collection

Chạy bằng Newman 6.2.3 tại http://127.0.0.1:8000. Bắt đầu 2026-11-27T21:45:01.958235+07:00.

- Request: 109/109 đạt.
- Endpoint: 48/48 đạt.
- Assertion: 229/229 đạt.
- Schema: 13 bảng, 129 cột, 21 khóa ngoại.

Xem [báo cáo HTML](latest.html) và [JSON](latest.json). Báo cáo không lưu token, OTP, mật khẩu hoặc body đăng nhập.

| Request | HTTP mong đợi | HTTP thực tế | Kết quả |
|---|---:|---:|---|
| 01 Root | 200 | 200 | PASS |
| 02 Health | 200 | 200 | PASS |
| 03 Login admin JSON | 200 | 200 | PASS |
| 04 Login employee JSON | 200 | 200 | PASS |
| 05 Login customer JSON | 200 | 200 | PASS |
| 06 OAuth2 form token | 200 | 200 | PASS |
| 07 Current session | 200 | 200 | PASS |
| 08 Wrong password | 401 | 401 | PASS |
| 09 Missing authentication | 401 | 401 | PASS |
| 10 Invalid JWT | 401 | 401 | PASS |
| 11 Customer profile | 200 | 200 | PASS |
| 12 Customer accounts | 200 | 200 | PASS |
| 13 Account detail | 200 | 200 | PASS |
| 14 Source balance before | 200 | 200 | PASS |
| 15 Admin accounts | 200 | 200 | PASS |
| 16 Other customer account forbidden | 403 | 403 | PASS |
| 17 Unknown account | 404 | 404 | PASS |
| 18 Reversed statement dates | 422 | 422 | PASS |
| 19 Register customer | 201 | 201 | PASS |
| 20 Duplicate registration | 409 | 409 | PASS |
| 21 Login pending customer | 200 | 200 | PASS |
| 22 KYC blocks transfer | 403 | 403 | PASS |
| 23 List pending customers | 200 | 200 | PASS |
| 24 Reject KYC requires reason | 422 | 422 | PASS |
| 25 Employee verifies KYC | 200 | 200 | PASS |
| 26 Customer cannot list users | 403 | 403 | PASS |
| 27 Employee cannot list users | 403 | 403 | PASS |
| 28 Create employee | 201 | 201 | PASS |
| 29 Admin users | 200 | 200 | PASS |
| 30 Employee can read accounts | 200 | 200 | PASS |
| 31 Admin report baseline | 200 | 200 | PASS |
| 32 List payees | 200 | 200 | PASS |
| 33 Add payee | 201 | 201 | PASS |
| 34 Duplicate payee | 409 | 409 | PASS |
| 35 Negative amount | 422 | 422 | PASS |
| 36 Insufficient balance | 409 | 409 | PASS |
| 37 Same account transfer | 422 | 422 | PASS |
| 38 Create internal transfer | 201 | 201 | PASS |
| 39 Pending transfer leaves balance unchanged | 200 | 200 | PASS |
| 40 Malformed OTP | 422 | 422 | PASS |
| 41 Incorrect transfer OTP | 400 | 400 | PASS |
| 42 Verify internal transfer | 200 | 200 | PASS |
| 43 Repeat transfer confirmation | 409 | 409 | PASS |
| 44 Internal source balance | 200 | 200 | PASS |
| 45 Internal destination balance | 200 | 200 | PASS |
| 46 Create interbank mock transfer | 201 | 201 | PASS |
| 47 Verify interbank mock | 200 | 200 | PASS |
| 48 Source balance after transfers | 200 | 200 | PASS |
| 49 List invoices | 200 | 200 | PASS |
| 50 Invoice detail | 200 | 200 | PASS |
| 51 Create payment | 201 | 201 | PASS |
| 52 Pending payment leaves balance unchanged | 200 | 200 | PASS |
| 53 Incorrect payment OTP | 400 | 400 | PASS |
| 54 Verify payment | 200 | 200 | PASS |
| 55 Invoice now paid | 200 | 200 | PASS |
| 56 Repeat payment confirmation | 409 | 409 | PASS |
| 57 Pay paid invoice again | 409 | 409 | PASS |
| 58 Final source balance | 200 | 200 | PASS |
| 59 Final destination balance | 200 | 200 | PASS |
| 60 Filtered transaction history | 200 | 200 | PASS |
| 61 Account statement | 200 | 200 | PASS |
| 62 Personal summary | 200 | 200 | PASS |
| 63 Expenses by category | 200 | 200 | PASS |
| 64 Monthly expenses | 200 | 200 | PASS |
| 65 Delete test payee | 204 | 204 | PASS |
| 66 Deleted payee absent | 200 | 200 | PASS |
| 67 Delete payee again | 404 | 404 | PASS |
| 68 Admin transaction report | 200 | 200 | PASS |
| 69 Audit events | 200 | 200 | PASS |
| 70 Catalogs | 200 | 200 | PASS |
| 71 Catalogs require login | 401 | 401 | PASS |
| 72 Statement PDF export | 200 | 200 | PASS |
| 73 Payment receipt PDF | 200 | 200 | PASS |
| 74 Admin report XLSX | 200 | 200 | PASS |
| 75 Statement export forbidden for staff | 403 | 403 | PASS |
| 76 Search transactions by code | 200 | 200 | PASS |
| 77 Sort outside whitelist | 422 | 422 | PASS |
| 78 Transactions CSV export | 200 | 200 | PASS |
| 79 Customers XLSX export | 200 | 200 | PASS |
| 80 Customer list masks identity | 200 | 200 | PASS |
| 81 Employee creates invoice | 201 | 201 | PASS |
| 82 Duplicate invoice code | 409 | 409 | PASS |
| 83 Import sample file (dry run) | 200 | 200 | PASS |
| 84 Forgot password unknown e-mail | 200 | 200 | PASS |
| 85 Forgot password registered user | 200 | 200 | PASS |
| 86 Find reset e-mail in Mailpit | 200 | 200 | PASS |
| 87 Read reset token from e-mail | 200 | 200 | PASS |
| 88 Reset with invalid token | 400 | 400 | PASS |
| 89 Reset password with e-mailed token | 200 | 200 | PASS |
| 90 Old token revoked after reset | 401 | 401 | PASS |
| 91 Login with new password | 200 | 200 | PASS |
| 92 Change password | 200 | 200 | PASS |
| 93 Enable 2FA | 200 | 200 | PASS |
| 94 Login asks for second factor | 200 | 200 | PASS |
| 95 Verify login OTP | 200 | 200 | PASS |
| 96 Disable 2FA | 200 | 200 | PASS |
| 97 Notification inbox | 200 | 200 | PASS |
| 98 Mark notification read | 200 | 200 | PASS |
| 99 Other user's notification | 404 | 404 | PASS |
| 100 Mark all read | 200 | 200 | PASS |
| 101 Queue transaction export | 202 | 202 | PASS |
| 102 Job finished | 200 | 200 | PASS |
| 103 Download job file | 200 | 200 | PASS |
| 104 Job hidden from other users | 404 | 404 | PASS |
| 105 Dashboard HTML | 200 | 200 | PASS |
| 106 Admin dashboard | 200 | 200 | PASS |
| 107 Employee dashboard | 200 | 200 | PASS |
| 108 Customer cannot read staff dashboard | 403 | 403 | PASS |
| 109 Staff dashboard requires login | 401 | 401 | PASS |
