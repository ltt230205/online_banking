-- Stored routines used by app/repositories/.
-- FUNCTION  (fn_*): returns rows or a value, called with SELECT.
-- PROCEDURE (sp_*): write only, called with CALL.
-- No routine commits; the service layer owns the transaction.

------------------------------------------------------------------------------
-- System
------------------------------------------------------------------------------

CREATE FUNCTION fn_health_check() RETURNS INTEGER
LANGUAGE sql STABLE AS $$
    SELECT 1;
$$;

------------------------------------------------------------------------------
-- Users and roles
------------------------------------------------------------------------------

CREATE FUNCTION fn_user_get(p_id BIGINT)
RETURNS TABLE (id BIGINT, role_id SMALLINT, username VARCHAR, email VARCHAR, password_hash VARCHAR,
               status VARCHAR, created_at TIMESTAMPTZ, last_login_at TIMESTAMPTZ, role_name VARCHAR)
LANGUAGE sql STABLE AS $$
    SELECT u.id, u.role_id, u.username, u.email, u.password_hash, u.status, u.created_at, u.last_login_at, r.name
    FROM users u JOIN roles r ON r.id = u.role_id
    WHERE u.id = p_id AND u.is_deleted = false;
$$;

CREATE FUNCTION fn_user_get_by_username(p_username TEXT)
RETURNS TABLE (id BIGINT, role_id SMALLINT, username VARCHAR, email VARCHAR, password_hash VARCHAR,
               status VARCHAR, created_at TIMESTAMPTZ, last_login_at TIMESTAMPTZ, role_name VARCHAR)
LANGUAGE sql STABLE AS $$
    SELECT u.id, u.role_id, u.username, u.email, u.password_hash, u.status, u.created_at, u.last_login_at, r.name
    FROM users u JOIN roles r ON r.id = u.role_id
    WHERE u.username = p_username AND u.is_deleted = false;
$$;

-- Includes soft-deleted users: username and email stay unique.
CREATE FUNCTION fn_user_find_duplicate(p_username TEXT, p_email TEXT)
RETURNS TABLE (id BIGINT, role_id SMALLINT, username VARCHAR, email VARCHAR, password_hash VARCHAR,
               status VARCHAR, created_at TIMESTAMPTZ, last_login_at TIMESTAMPTZ, role_name VARCHAR)
LANGUAGE sql STABLE AS $$
    SELECT u.id, u.role_id, u.username, u.email, u.password_hash, u.status, u.created_at, u.last_login_at, r.name
    FROM users u JOIN roles r ON r.id = u.role_id
    WHERE u.username = p_username OR u.email = p_email;
$$;

CREATE FUNCTION fn_user_list(p_offset BIGINT, p_limit BIGINT)
RETURNS TABLE (id BIGINT, role_id SMALLINT, username VARCHAR, email VARCHAR, password_hash VARCHAR,
               status VARCHAR, created_at TIMESTAMPTZ, last_login_at TIMESTAMPTZ, role_name VARCHAR)
LANGUAGE sql STABLE AS $$
    SELECT u.id, u.role_id, u.username, u.email, u.password_hash, u.status, u.created_at, u.last_login_at, r.name
    FROM users u JOIN roles r ON r.id = u.role_id
    ORDER BY u.id OFFSET p_offset LIMIT p_limit;
$$;

CREATE FUNCTION fn_role_get_by_name(p_name TEXT) RETURNS SETOF roles
LANGUAGE sql STABLE AS $$
    SELECT * FROM roles WHERE name = p_name;
$$;

CREATE FUNCTION fn_user_create(p_role_id INTEGER, p_username TEXT, p_email TEXT, p_password_hash TEXT)
RETURNS BIGINT
LANGUAGE sql AS $$
    INSERT INTO users (role_id, username, email, password_hash, status)
    VALUES (p_role_id, p_username, p_email, p_password_hash, 'ACTIVE')
    RETURNING id;
$$;

CREATE PROCEDURE sp_user_set_last_login(p_id BIGINT, p_at TIMESTAMPTZ)
LANGUAGE sql AS $$
    UPDATE users SET last_login_at = p_at WHERE id = p_id;
$$;

------------------------------------------------------------------------------
-- Customers and KYC
------------------------------------------------------------------------------

CREATE FUNCTION fn_customer_get_by_user_id(p_user_id BIGINT) RETURNS SETOF customers
LANGUAGE sql STABLE AS $$
    SELECT * FROM customers WHERE user_id = p_user_id AND is_deleted = false;
$$;

CREATE FUNCTION fn_customer_get(p_id BIGINT) RETURNS SETOF customers
LANGUAGE sql STABLE AS $$
    SELECT * FROM customers WHERE id = p_id AND is_deleted = false;
$$;

CREATE FUNCTION fn_customer_identity_exists(p_identity_number TEXT) RETURNS BOOLEAN
LANGUAGE sql STABLE AS $$
    SELECT EXISTS (SELECT 1 FROM customers WHERE identity_number = p_identity_number);
$$;

-- CUS + id padded to at least 6 digits (never truncated).
CREATE FUNCTION fn_customer_next_code() RETURNS TEXT
LANGUAGE sql STABLE AS $$
    SELECT 'CUS' || lpad(n::text, greatest(6, length(n::text)), '0')
    FROM (SELECT COALESCE(MAX(id), 0) + 1 AS n FROM customers) AS next_id;
$$;

-- Creates the customer and its first pending KYC request.
CREATE FUNCTION fn_customer_create(p_user_id BIGINT, p_code TEXT, p_full_name TEXT, p_date_of_birth DATE,
                                   p_identity_number TEXT, p_phone TEXT, p_address TEXT)
RETURNS SETOF customers
LANGUAGE sql AS $$
    WITH new_customer AS (
        INSERT INTO customers (user_id, customer_code, full_name, date_of_birth, identity_number, phone, address, kyc_status)
        VALUES (p_user_id, p_code, p_full_name, p_date_of_birth, p_identity_number, p_phone, p_address, 'PENDING')
        RETURNING *
    ), new_request AS (
        INSERT INTO kyc_requests (customer_id, status)
        SELECT id, 'PENDING' FROM new_customer
    )
    SELECT * FROM new_customer;
$$;

CREATE FUNCTION fn_customer_list(p_offset BIGINT, p_limit BIGINT, p_kyc_status TEXT) RETURNS SETOF customers
LANGUAGE sql STABLE AS $$
    SELECT * FROM customers
    WHERE is_deleted = false AND (p_kyc_status IS NULL OR kyc_status = p_kyc_status)
    ORDER BY id OFFSET p_offset LIMIT p_limit;
$$;

-- Optimistic lock: returns NULL when the version no longer matches.
CREATE FUNCTION fn_customer_update_kyc(p_id BIGINT, p_expected_version INTEGER, p_status TEXT, p_verified_at TIMESTAMPTZ)
RETURNS INTEGER
LANGUAGE sql AS $$
    UPDATE customers SET kyc_status = p_status, kyc_verified_at = p_verified_at, version = version + 1
    WHERE id = p_id AND version = p_expected_version
    RETURNING version;
$$;

CREATE PROCEDURE sp_kyc_close_pending(p_customer_id BIGINT, p_status TEXT, p_actor_id BIGINT, p_reason TEXT)
LANGUAGE sql AS $$
    UPDATE kyc_requests
    SET status = p_status, reviewed_by = p_actor_id, reviewed_at = now(), rejection_reason = p_reason
    WHERE id = (SELECT id FROM kyc_requests WHERE customer_id = p_customer_id AND status = 'PENDING'
                ORDER BY submitted_at DESC LIMIT 1 FOR UPDATE);
$$;

------------------------------------------------------------------------------
-- Accounts and ledger entries
------------------------------------------------------------------------------

CREATE FUNCTION fn_account_list_for_customer(p_customer_id BIGINT)
RETURNS TABLE (id BIGINT, customer_id BIGINT, account_number VARCHAR, account_type VARCHAR, balance NUMERIC,
               currency VARCHAR, status VARCHAR, version INTEGER, created_at TIMESTAMPTZ, customer_name VARCHAR)
LANGUAGE sql STABLE AS $$
    SELECT a.id, a.customer_id, a.account_number, a.account_type, a.balance, a.currency, a.status, a.version,
           a.created_at, c.full_name
    FROM accounts a JOIN customers c ON c.id = a.customer_id
    WHERE a.customer_id = p_customer_id AND a.is_deleted = false
    ORDER BY a.id;
$$;

CREATE FUNCTION fn_account_list(p_offset BIGINT, p_limit BIGINT)
RETURNS TABLE (id BIGINT, customer_id BIGINT, account_number VARCHAR, account_type VARCHAR, balance NUMERIC,
               currency VARCHAR, status VARCHAR, version INTEGER, created_at TIMESTAMPTZ, customer_name VARCHAR)
LANGUAGE sql STABLE AS $$
    SELECT a.id, a.customer_id, a.account_number, a.account_type, a.balance, a.currency, a.status, a.version,
           a.created_at, c.full_name
    FROM accounts a JOIN customers c ON c.id = a.customer_id
    WHERE a.is_deleted = false
    ORDER BY a.id OFFSET p_offset LIMIT p_limit;
$$;

CREATE FUNCTION fn_account_get(p_id BIGINT)
RETURNS TABLE (id BIGINT, customer_id BIGINT, account_number VARCHAR, account_type VARCHAR, balance NUMERIC,
               currency VARCHAR, status VARCHAR, version INTEGER, created_at TIMESTAMPTZ, customer_name VARCHAR)
LANGUAGE sql STABLE AS $$
    SELECT a.id, a.customer_id, a.account_number, a.account_type, a.balance, a.currency, a.status, a.version,
           a.created_at, c.full_name
    FROM accounts a JOIN customers c ON c.id = a.customer_id
    WHERE a.id = p_id AND a.is_deleted = false;
$$;

CREATE FUNCTION fn_account_get_by_number(p_account_number TEXT)
RETURNS TABLE (id BIGINT, customer_id BIGINT, account_number VARCHAR, account_type VARCHAR, balance NUMERIC,
               currency VARCHAR, status VARCHAR, version INTEGER, created_at TIMESTAMPTZ, customer_name VARCHAR)
LANGUAGE sql STABLE AS $$
    SELECT a.id, a.customer_id, a.account_number, a.account_type, a.balance, a.currency, a.status, a.version,
           a.created_at, c.full_name
    FROM accounts a JOIN customers c ON c.id = a.customer_id
    WHERE a.account_number = p_account_number AND a.is_deleted = false;
$$;

-- Locks account rows in id order to avoid deadlocks between opposite transfers.
CREATE FUNCTION fn_account_lock(p_ids BIGINT[])
RETURNS TABLE (id BIGINT, customer_id BIGINT, account_number VARCHAR, account_type VARCHAR, balance NUMERIC,
               currency VARCHAR, status VARCHAR, version INTEGER, created_at TIMESTAMPTZ, customer_name VARCHAR)
LANGUAGE sql AS $$
    SELECT a.id, a.customer_id, a.account_number, a.account_type, a.balance, a.currency, a.status, a.version,
           a.created_at, c.full_name
    FROM accounts a JOIN customers c ON c.id = a.customer_id
    WHERE a.id = ANY (p_ids) AND a.is_deleted = false
    ORDER BY a.id
    FOR UPDATE OF a;
$$;

-- Optimistic lock: returns NULL when the version no longer matches.
CREATE FUNCTION fn_account_set_balance(p_id BIGINT, p_expected_version INTEGER, p_balance NUMERIC)
RETURNS INTEGER
LANGUAGE sql AS $$
    UPDATE accounts SET balance = p_balance, version = version + 1
    WHERE id = p_id AND version = p_expected_version
    RETURNING version;
$$;

CREATE PROCEDURE sp_entry_add(p_transaction_id BIGINT, p_account_id BIGINT, p_entry_type TEXT, p_amount NUMERIC,
                              p_balance_before NUMERIC, p_balance_after NUMERIC)
LANGUAGE sql AS $$
    INSERT INTO transaction_entries (transaction_id, account_id, entry_type, amount, balance_before, balance_after)
    VALUES (p_transaction_id, p_account_id, p_entry_type, p_amount, p_balance_before, p_balance_after);
$$;

CREATE FUNCTION fn_statement_rows(p_account_id BIGINT, p_from_date TIMESTAMPTZ, p_to_date TIMESTAMPTZ)
RETURNS TABLE (created_at TIMESTAMPTZ, transaction_code VARCHAR, description VARCHAR, entry_type VARCHAR,
               amount NUMERIC, balance_before NUMERIC, balance_after NUMERIC)
LANGUAGE sql STABLE AS $$
    SELECT e.created_at, t.transaction_code, t.description, e.entry_type, e.amount, e.balance_before, e.balance_after
    FROM transaction_entries e JOIN transactions t ON t.id = e.transaction_id
    WHERE e.account_id = p_account_id AND e.created_at >= p_from_date AND e.created_at <= p_to_date
      AND t.status = 'SUCCESS'
    ORDER BY e.created_at, e.id;
$$;

CREATE FUNCTION fn_statement_previous_entry(p_account_id BIGINT, p_from_date TIMESTAMPTZ)
RETURNS TABLE (created_at TIMESTAMPTZ, transaction_code VARCHAR, description VARCHAR, entry_type VARCHAR,
               amount NUMERIC, balance_before NUMERIC, balance_after NUMERIC)
LANGUAGE sql STABLE AS $$
    SELECT e.created_at, t.transaction_code, t.description, e.entry_type, e.amount, e.balance_before, e.balance_after
    FROM transaction_entries e JOIN transactions t ON t.id = e.transaction_id
    WHERE e.account_id = p_account_id AND e.created_at < p_from_date AND t.status = 'SUCCESS'
    ORDER BY e.created_at DESC, e.id DESC
    LIMIT 1;
$$;

------------------------------------------------------------------------------
-- Payees
------------------------------------------------------------------------------

CREATE FUNCTION fn_payee_list(p_customer_id BIGINT) RETURNS SETOF payees
LANGUAGE sql STABLE AS $$
    SELECT * FROM payees WHERE customer_id = p_customer_id AND is_deleted = false ORDER BY id;
$$;

CREATE FUNCTION fn_payee_get(p_id BIGINT) RETURNS SETOF payees
LANGUAGE sql STABLE AS $$
    SELECT * FROM payees WHERE id = p_id AND is_deleted = false;
$$;

-- A payee is internal when it links to one of our accounts.
CREATE FUNCTION fn_payee_create(p_customer_id BIGINT, p_nickname TEXT, p_account_number TEXT, p_account_name TEXT,
                                p_bank_code TEXT, p_linked_account_id BIGINT)
RETURNS SETOF payees
LANGUAGE sql AS $$
    INSERT INTO payees (customer_id, nickname, account_number, account_name, bank_code, is_internal, linked_account_id)
    VALUES (p_customer_id, p_nickname, p_account_number, p_account_name, p_bank_code,
            p_linked_account_id IS NOT NULL, p_linked_account_id)
    RETURNING *;
$$;

CREATE PROCEDURE sp_payee_soft_delete(p_id BIGINT)
LANGUAGE sql AS $$
    UPDATE payees SET is_deleted = true WHERE id = p_id;
$$;

------------------------------------------------------------------------------
-- Transactions
------------------------------------------------------------------------------

CREATE FUNCTION fn_transaction_get(p_id BIGINT) RETURNS SETOF transactions
LANGUAGE sql STABLE AS $$
    SELECT * FROM transactions WHERE id = p_id;
$$;

CREATE FUNCTION fn_transaction_get_for_update(p_id BIGINT) RETURNS SETOF transactions
LANGUAGE sql AS $$
    SELECT * FROM transactions WHERE id = p_id FOR UPDATE;
$$;

CREATE FUNCTION fn_transaction_create(p_code TEXT, p_type TEXT, p_source_account_id BIGINT,
                                      p_destination_account_id BIGINT, p_destination_account_number TEXT,
                                      p_destination_bank_code TEXT, p_destination_account_name TEXT,
                                      p_amount NUMERIC, p_currency TEXT, p_description TEXT, p_initiated_by BIGINT)
RETURNS SETOF transactions
LANGUAGE sql AS $$
    INSERT INTO transactions (transaction_code, transaction_type, status, source_account_id, destination_account_id,
                              destination_account_number, destination_bank_code, destination_account_name,
                              amount, fee, currency, description, initiated_by)
    VALUES (p_code, p_type, 'PENDING', p_source_account_id, p_destination_account_id,
            p_destination_account_number, p_destination_bank_code, p_destination_account_name,
            p_amount, 0, p_currency, p_description, p_initiated_by)
    RETURNING *;
$$;

CREATE FUNCTION fn_transaction_set_status(p_id BIGINT, p_status TEXT, p_completed_at TIMESTAMPTZ, p_failure_reason TEXT)
RETURNS SETOF transactions
LANGUAGE sql AS $$
    UPDATE transactions SET status = p_status, completed_at = p_completed_at, failure_reason = p_failure_reason
    WHERE id = p_id
    RETURNING *;
$$;

-- A NULL filter means "do not filter". p_customer_id matches either side of the transaction.
CREATE FUNCTION fn_transaction_count(p_customer_id BIGINT, p_type TEXT, p_status TEXT,
                                     p_from_date TIMESTAMPTZ, p_to_date TIMESTAMPTZ)
RETURNS BIGINT
LANGUAGE sql STABLE AS $$
    SELECT COUNT(*) FROM transactions t
    WHERE (p_type IS NULL OR t.transaction_type = p_type)
      AND (p_status IS NULL OR t.status = p_status)
      AND (p_customer_id IS NULL
           OR t.source_account_id IN (SELECT id FROM accounts WHERE customer_id = p_customer_id)
           OR t.destination_account_id IN (SELECT id FROM accounts WHERE customer_id = p_customer_id))
      AND (p_from_date IS NULL OR t.created_at >= p_from_date)
      AND (p_to_date IS NULL OR t.created_at <= p_to_date);
$$;

-- Keep the filters identical to fn_transaction_count.
CREATE FUNCTION fn_transaction_list(p_customer_id BIGINT, p_type TEXT, p_status TEXT,
                                    p_from_date TIMESTAMPTZ, p_to_date TIMESTAMPTZ,
                                    p_offset BIGINT, p_limit BIGINT)
RETURNS SETOF transactions
LANGUAGE sql STABLE AS $$
    SELECT t.* FROM transactions t
    WHERE (p_type IS NULL OR t.transaction_type = p_type)
      AND (p_status IS NULL OR t.status = p_status)
      AND (p_customer_id IS NULL
           OR t.source_account_id IN (SELECT id FROM accounts WHERE customer_id = p_customer_id)
           OR t.destination_account_id IN (SELECT id FROM accounts WHERE customer_id = p_customer_id))
      AND (p_from_date IS NULL OR t.created_at >= p_from_date)
      AND (p_to_date IS NULL OR t.created_at <= p_to_date)
    ORDER BY t.created_at DESC, t.id DESC
    OFFSET p_offset LIMIT p_limit;
$$;

------------------------------------------------------------------------------
-- Invoices and payments
------------------------------------------------------------------------------

CREATE FUNCTION fn_invoice_list(p_customer_id BIGINT) RETURNS SETOF invoices
LANGUAGE sql STABLE AS $$
    SELECT * FROM invoices WHERE customer_id = p_customer_id AND is_deleted = false ORDER BY due_date;
$$;

CREATE FUNCTION fn_invoice_get(p_id BIGINT) RETURNS SETOF invoices
LANGUAGE sql STABLE AS $$
    SELECT * FROM invoices WHERE id = p_id AND is_deleted = false;
$$;

CREATE FUNCTION fn_invoice_get_for_update(p_id BIGINT) RETURNS SETOF invoices
LANGUAGE sql AS $$
    SELECT * FROM invoices WHERE id = p_id AND is_deleted = false FOR UPDATE;
$$;

-- Optimistic lock: returns NULL when the version no longer matches.
CREATE FUNCTION fn_invoice_mark_paid(p_id BIGINT, p_expected_version INTEGER, p_paid_at TIMESTAMPTZ)
RETURNS INTEGER
LANGUAGE sql AS $$
    UPDATE invoices SET status = 'PAID', paid_at = p_paid_at, version = version + 1
    WHERE id = p_id AND version = p_expected_version
    RETURNING version;
$$;

CREATE FUNCTION fn_payment_get(p_id BIGINT) RETURNS SETOF payments
LANGUAGE sql STABLE AS $$
    SELECT * FROM payments WHERE id = p_id;
$$;

CREATE FUNCTION fn_payment_get_for_update(p_id BIGINT) RETURNS SETOF payments
LANGUAGE sql AS $$
    SELECT * FROM payments WHERE id = p_id FOR UPDATE;
$$;

CREATE FUNCTION fn_payment_create(p_code TEXT, p_invoice_id BIGINT, p_account_id BIGINT,
                                  p_transaction_id BIGINT, p_amount NUMERIC)
RETURNS SETOF payments
LANGUAGE sql AS $$
    INSERT INTO payments (payment_code, invoice_id, account_id, transaction_id, amount, fee, status)
    VALUES (p_code, p_invoice_id, p_account_id, p_transaction_id, p_amount, 0, 'PENDING')
    RETURNING *;
$$;

CREATE FUNCTION fn_payment_complete(p_id BIGINT, p_completed_at TIMESTAMPTZ) RETURNS SETOF payments
LANGUAGE sql AS $$
    UPDATE payments SET status = 'SUCCESS', completed_at = p_completed_at WHERE id = p_id
    RETURNING *;
$$;

------------------------------------------------------------------------------
-- OTP
------------------------------------------------------------------------------

CREATE PROCEDURE sp_otp_create(p_user_id BIGINT, p_purpose TEXT, p_code_hash TEXT, p_expires_at TIMESTAMPTZ,
                               p_transaction_id BIGINT, p_payment_id BIGINT)
LANGUAGE sql AS $$
    INSERT INTO otp_codes (user_id, purpose, code_hash, expires_at, transaction_id, payment_id)
    VALUES (p_user_id, p_purpose, p_code_hash, p_expires_at, p_transaction_id, p_payment_id);
$$;

CREATE FUNCTION fn_otp_latest_unconsumed(p_user_id BIGINT, p_purpose TEXT, p_transaction_id BIGINT, p_payment_id BIGINT)
RETURNS SETOF otp_codes
LANGUAGE sql AS $$
    SELECT * FROM otp_codes
    WHERE user_id = p_user_id AND purpose = p_purpose AND consumed_at IS NULL
      AND transaction_id IS NOT DISTINCT FROM p_transaction_id
      AND payment_id IS NOT DISTINCT FROM p_payment_id
    ORDER BY created_at DESC
    LIMIT 1
    FOR UPDATE;
$$;

CREATE PROCEDURE sp_otp_increment_failed(p_id BIGINT)
LANGUAGE sql AS $$
    UPDATE otp_codes SET failed_attempts = failed_attempts + 1 WHERE id = p_id;
$$;

CREATE PROCEDURE sp_otp_consume(p_id BIGINT, p_consumed_at TIMESTAMPTZ)
LANGUAGE sql AS $$
    UPDATE otp_codes SET consumed_at = p_consumed_at WHERE id = p_id;
$$;

------------------------------------------------------------------------------
-- Notifications and audit logs
------------------------------------------------------------------------------

CREATE PROCEDURE sp_notification_create(p_user_id BIGINT, p_event_type TEXT, p_title TEXT, p_content TEXT)
LANGUAGE sql AS $$
    INSERT INTO notifications (user_id, event_type, title, content)
    VALUES (p_user_id, p_event_type, p_title, p_content);
$$;

CREATE PROCEDURE sp_audit_create(p_user_id BIGINT, p_action TEXT, p_resource_type TEXT, p_resource_id TEXT,
                                 p_before_data JSONB, p_after_data JSONB)
LANGUAGE sql AS $$
    INSERT INTO audit_logs (user_id, action, resource_type, resource_id, before_data, after_data)
    VALUES (p_user_id, p_action, p_resource_type, p_resource_id, p_before_data, p_after_data);
$$;

CREATE FUNCTION fn_audit_list(p_offset BIGINT, p_limit BIGINT)
RETURNS TABLE (id BIGINT, user_id BIGINT, action VARCHAR, resource_type VARCHAR, resource_id VARCHAR,
               created_at TIMESTAMPTZ)
LANGUAGE sql STABLE AS $$
    SELECT a.id, a.user_id, a.action, a.resource_type, a.resource_id, a.created_at
    FROM audit_logs a
    ORDER BY a.created_at DESC OFFSET p_offset LIMIT p_limit;
$$;

------------------------------------------------------------------------------
-- Reports
------------------------------------------------------------------------------

CREATE FUNCTION fn_report_summary(p_customer_id BIGINT)
RETURNS TABLE (total_balance NUMERIC, total_income NUMERIC, total_expense NUMERIC, transaction_count BIGINT)
LANGUAGE sql STABLE AS $$
    SELECT (SELECT COALESCE(SUM(balance), 0) FROM accounts WHERE customer_id = p_customer_id AND is_deleted = false),
           COALESCE(SUM(CASE WHEN e.entry_type = 'CREDIT' THEN e.amount ELSE 0 END), 0),
           COALESCE(SUM(CASE WHEN e.entry_type = 'DEBIT' THEN e.amount ELSE 0 END), 0),
           COUNT(e.id)
    FROM transaction_entries e
    JOIN accounts a ON a.id = e.account_id
    JOIN transactions t ON t.id = e.transaction_id
    WHERE a.customer_id = p_customer_id AND t.status = 'SUCCESS';
$$;

CREATE FUNCTION fn_report_expenses_by_category(p_customer_id BIGINT)
RETURNS TABLE (category VARCHAR, amount NUMERIC)
LANGUAGE sql STABLE AS $$
    SELECT t.transaction_type, SUM(e.amount)
    FROM transactions t
    JOIN transaction_entries e ON e.transaction_id = t.id
    JOIN accounts a ON a.id = e.account_id
    WHERE a.customer_id = p_customer_id AND e.entry_type = 'DEBIT' AND t.status = 'SUCCESS'
    GROUP BY t.transaction_type
    ORDER BY t.transaction_type;
$$;

CREATE FUNCTION fn_report_monthly_expenses(p_customer_id BIGINT)
RETURNS TABLE (month TEXT, amount NUMERIC)
LANGUAGE sql STABLE AS $$
    SELECT to_char(e.created_at, 'YYYY-MM'), SUM(e.amount)
    FROM transaction_entries e
    JOIN transactions t ON t.id = e.transaction_id
    JOIN accounts a ON a.id = e.account_id
    WHERE a.customer_id = p_customer_id AND e.entry_type = 'DEBIT' AND t.status = 'SUCCESS'
    GROUP BY to_char(e.created_at, 'YYYY-MM')
    ORDER BY 1;
$$;

CREATE FUNCTION fn_report_admin_transactions()
RETURNS TABLE (total_transactions BIGINT, successful_transactions BIGINT, failed_transactions BIGINT,
               total_transfer_amount NUMERIC)
LANGUAGE sql STABLE AS $$
    SELECT COUNT(*),
           COUNT(*) FILTER (WHERE status = 'SUCCESS'),
           COUNT(*) FILTER (WHERE status = 'FAILED'),
           COALESCE(SUM(amount) FILTER (WHERE status = 'SUCCESS'
                                        AND transaction_type IN ('INTERNAL_TRANSFER', 'INTERBANK_TRANSFER')), 0)
    FROM transactions;
$$;
