"use strict";
(() => {
  const el = (id) => document.getElementById(id);
  const labels = {INTERNAL_TRANSFER:"Chuyển nội bộ", INTERBANK_TRANSFER:"Liên ngân hàng", BILL_PAYMENT:"Hóa đơn", DEPOSIT:"Nộp tiền", WITHDRAWAL:"Rút tiền", FEE:"Phí"};
  const statuses = {SUCCESS:"Thành công", PENDING:"Đang chờ", FAILED:"Thất bại", CANCELLED:"Đã hủy"};
  const colors = ["#156e60", "#c0a565", "#6f9b88", "#3c5f67", "#cf8c70", "#a8bcb5"];
  const money = (value, currency = "VND") => new Intl.NumberFormat("vi-VN", {style:"currency", currency, maximumFractionDigits:4}).format(value);
  const number = (value) => new Intl.NumberFormat("vi-VN").format(value);
  const date = (value) => new Intl.DateTimeFormat("vi-VN", {dateStyle:"short", timeStyle:"short", timeZone:"Asia/Ho_Chi_Minh"}).format(new Date(value));
  let accessToken = null, challengeId = null, version = 0;
  let charts = [];

  function notice(message = "") { el("notice").textContent = message; el("notice").hidden = !message; }
  function node(tag, text, className) {
    const item = document.createElement(tag);
    if (text !== undefined) item.textContent = text;
    if (className) item.className = className;
    return item;
  }
  function resetChallenge() {
    challengeId = null;
    el("credentials").hidden = false; el("second-factor").hidden = true; el("cancel-otp").hidden = true;
    el("username").disabled = false; el("password").disabled = false;
    el("otp").disabled = true; el("otp").required = false; el("otp").value = "";
    el("login-hint").textContent = "Kết nối với tài khoản của bạn.";
    el("login-submit").textContent = "Đăng nhập →";
  }
  function logout() {
    version++; accessToken = null; resetChallenge();
    el("password").value = ""; el("workspace").hidden = true; el("login-view").hidden = false;
    charts.forEach((chart) => chart.destroy()); charts = [];
    ["metrics", "accounts", "transactions", "statement-account", "category-legend", "monthly-values"].forEach((id) => el(id).replaceChildren());
    el("login-submit").disabled = false; el("refresh").disabled = false;
    notice();
  }
  async function request(path, options = {}, token = accessToken) {
    const headers = {Accept:"application/json", ...options.headers};
    if (token) headers.Authorization = "Bearer " + token;
    if (options.body) headers["Content-Type"] = "application/json";
    const response = await fetch("/api/v1" + path, {...options, headers, cache:"no-store", credentials:"omit"});
    if (!response.ok) {
      const body = await response.json().catch(() => null);
      if (response.status === 401 && token && token === accessToken) {
        logout(); notice("Phiên đã hết hạn hoặc bị thu hồi. Vui lòng đăng nhập lại.");
      }
      const messages = {INVALID_CREDENTIALS:"Tên đăng nhập hoặc mật khẩu chưa đúng.", INVALID_OTP:"Mã OTP chưa đúng hoặc đã được sử dụng.", OTP_EXPIRED:"Mã OTP đã hết hạn. Quay lại để đăng nhập và nhận mã mới.", TOKEN_REVOKED:"Phiên đã bị thu hồi. Vui lòng đăng nhập lại.", INVALID_DATE_RANGE:"Vui lòng kiểm tra khoảng ngày sao kê.", RATE_LIMITED:"Bạn thao tác quá nhanh. Vui lòng chờ rồi thử lại."};
      const code = body?.error?.code;
      throw new Error(messages[code] || (response.status === 401 ? "Phiên đã hết hạn. Vui lòng đăng nhập lại." : `Không thể tải dữ liệu (${response.status}). Vui lòng thử lại.`));
    }
    return response;
  }
  async function json(path) { return (await request(path)).json(); }
  function metric(label, value, unit = "") {
    const card = node("article", undefined, "metric");
    card.append(node("div", label, "metric-label"), node("p", value, "metric-value"), node("div", unit, "metric-unit"));
    return card;
  }
  function drawChart(id, entries, kind, isMoney) {
    const canvas = el(id + "-chart"), empty = el(id + "-empty");
    const legend = el(id === "category" ? "category-legend" : "monthly-values");
    legend.replaceChildren(...entries.map((entry) => node("span", `${entry.label}: ${isMoney ? money(entry.value) : number(entry.value)}`)));
    const hasData = entries.length > 0 && entries.some((entry) => Number(entry.value) > 0);
    empty.hidden = hasData; canvas.hidden = !hasData;
    if (!hasData || typeof Chart === "undefined") return;
    const config = {
      type:kind,
      data:{labels:entries.map((entry) => entry.label), datasets:[{
        data:entries.map((entry) => Number(entry.value)), backgroundColor:kind === "bar" ? "#156e60" : colors,
        borderWidth:0, borderRadius:kind === "bar" ? 4 : 0,
      }]},
      options:{responsive:true, maintainAspectRatio:false, plugins:{
        legend:{display:false}, tooltip:{callbacks:{label:(context) => isMoney ? money(context.raw) : number(context.raw)}},
      }},
    };
    if (kind === "doughnut") config.options.cutout = "74%";
    else config.options.scales = {x:{grid:{display:false},ticks:{maxRotation:40}},y:{beginAtZero:true,ticks:{precision:0},grid:{color:"#edf0ea"}}};
    charts.push(new Chart(canvas, config));
  }
  function renderAccounts(accounts) {
    el("accounts").replaceChildren(...accounts.map((account) => {
      const row = node("div", undefined, "account"), info = node("div");
      info.append(node("p", account.account_number), node("small", `${account.account_type} · ${account.status}`));
      row.append(info, node("p", money(account.balance, account.currency), "account-balance")); return row;
    }));
    if (!accounts.length) el("accounts").append(node("p", "Bạn chưa có tài khoản ngân hàng.", "empty"));
    el("statement-account").replaceChildren(...accounts.map((account) => {
      const option = node("option", `${account.account_number} · ${account.currency}`); option.value = account.id; return option;
    }));
    el("statement-form").querySelector("button").disabled = !accounts.length;
  }
  function renderTransactions(items) {
    el("transactions-empty").hidden = items.length > 0;
    el("transactions").replaceChildren(...items.map((item) => {
      const row = node("tr"), info = node("td", item.transaction_code), state = node("td");
      info.append(node("small", item.description || ""));
      state.append(node("span", statuses[item.status] || item.status, "badge " + (item.status === "PENDING" ? "pending" : item.status === "SUCCESS" ? "" : "failed")));
      row.append(node("td", date(item.created_at)), info, node("td", labels[item.transaction_type] || item.transaction_type), node("td", money(item.amount, item.currency)), state); return row;
    }));
  }
  async function loadDashboard() {
    const revision = version;
    el("refresh").disabled = true; notice();
    try {
      const user = await json("/auth/me");
      if (revision !== version) return;
      const customer = user.role_name === "CUSTOMER";
      const data = customer ? await Promise.all([json("/reports/me/summary"), json("/reports/me/expenses-by-category"), json("/reports/me/monthly-expenses"), json("/accounts"), json("/transactions?page_size=10&sort=-created_at")]) : [await json("/reports/staff/dashboard")];
      if (revision !== version) return;
      charts.forEach((chart) => chart.destroy()); charts = [];
      el("role-label").textContent = customer ? "KHÔNG GIAN CÁ NHÂN" : user.role_name === "ADMIN" ? "KHÔNG GIAN QUẢN TRỊ" : "KHÔNG GIAN NHÂN VIÊN";
      el("welcome").textContent = `Xin chào, ${user.username}`;
      el("updated").textContent = "Cập nhật lúc " + date(new Date());
      el("customer-tools").hidden = !customer; el("recent-panel").hidden = !customer;
      el("category-title").textContent = customer ? "Chi tiêu theo loại" : "Giao dịch theo loại & trạng thái";
      el("monthly-title").textContent = customer ? "Chi tiêu theo tháng" : "Giao dịch thành công theo tháng";
      const summary = customer ? data[0] : data[0].summary;
      el("metrics").replaceChildren(...(customer ? [metric("Tổng số dư", money(summary.total_balance), "Trên các tài khoản của bạn"), metric("Tổng thu", money(summary.total_income), "Theo bút toán thành công"), metric("Tổng chi", money(summary.total_expense), "Theo bút toán thành công"), metric("Số bút toán", number(summary.transaction_count), "Toàn bộ lịch sử")] : [metric("Tổng giao dịch", number(summary.total_transactions), "Toàn hệ thống"), metric("Giao dịch thành công", number(summary.successful_transactions)), metric("Giao dịch thất bại", number(summary.failed_transactions)), metric("Khách chờ KYC", number(data[0].pending_kyc_count), "Hồ sơ PENDING")]));
      const categories = customer ? data[1].map((row) => ({label:labels[row.category] || row.category, value:row.amount})) : data[0].breakdown.map((row) => ({label:`${labels[row.transaction_type] || row.transaction_type} · ${statuses[row.status] || row.status}`, value:row.transaction_count}));
      const monthly = customer ? data[2].map((row) => ({label:row.month, value:row.amount})) : data[0].monthly.map((row) => ({label:row.month, value:row.transaction_count}));
      drawChart("category", categories, "doughnut", customer); drawChart("monthly", monthly, "bar", customer);
      el("chart-warning").hidden = typeof Chart !== "undefined";
      if (customer) { renderAccounts(data[3]); renderTransactions(data[4].items); }
      el("login-view").hidden = true; el("workspace").hidden = false;
      // Chart.js was created while the login view was shown; resize after revealing its canvas.
      charts.forEach((chart) => chart.resize());
    } catch (error) { if (revision === version) notice(error.message || "Không kết nối được hệ thống."); }
    finally { if (revision === version) el("refresh").disabled = false; }
  }
  el("login-form").addEventListener("submit", async (event) => {
    event.preventDefault(); const revision = version; el("login-submit").disabled = true; notice();
    try {
      const secondFactor = challengeId !== null;
      const data = secondFactor ? {challenge_id:challengeId, otp:el("otp").value} : {username:el("username").value.trim(), password:el("password").value};
      const result = await (await request(secondFactor ? "/auth/login/2fa" : "/auth/login", {method:"POST", body:JSON.stringify(data)}, null)).json();
      if (revision !== version) return;
      if (result.two_factor_required) {
        challengeId = result.challenge_id; el("credentials").hidden = true; el("second-factor").hidden = false;
        el("username").disabled = true; el("password").disabled = true; el("otp").disabled = false; el("otp").required = true;
        el("cancel-otp").hidden = false; el("login-submit").textContent = "Xác nhận OTP →";
        el("login-hint").textContent = "Xác nhận để hoàn tất đăng nhập."; el("otp").focus();
      } else {
        accessToken = result.access_token; challengeId = null; el("otp").value = ""; await loadDashboard();
      }
    } catch (error) { if (revision === version) notice(error.message || "Không kết nối được hệ thống."); }
    finally { el("password").value = ""; el("login-submit").disabled = false; }
  });
  el("cancel-otp").addEventListener("click", () => { version++; resetChallenge(); notice(); });
  el("logout").addEventListener("click", logout);
  el("refresh").addEventListener("click", loadDashboard);
  el("statement-form").addEventListener("submit", async (event) => {
    event.preventDefault(); notice();
    const revision = version, button = event.currentTarget.querySelector("button");
    const accountId = el("statement-account").value, format = el("statement-format").value;
    const from = el("from-date").value, to = el("to-date").value;
    if (from > to) { notice("Ngày bắt đầu phải trước hoặc bằng ngày kết thúc."); return; }
    button.disabled = true;
    try {
      // Interpret date-only input in Viet Nam time; backend computes all balances/totals.
      const params = new URLSearchParams({from_date:from + "T00:00:00+07:00", to_date:to + "T23:59:59.999999+07:00", format});
      const response = await request(`/accounts/${encodeURIComponent(accountId)}/statement/export?${params}`);
      const blob = await response.blob(); if (revision !== version) return;
      const url = URL.createObjectURL(blob), link = node("a");
      link.href = url; link.download = `sao-ke-${accountId}.${format}`; link.click(); setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (error) { if (revision === version) notice(error.message || "Không tải được sao kê."); }
    finally { button.disabled = false; }
  });
  const today = new Intl.DateTimeFormat("en-CA", {timeZone:"Asia/Ho_Chi_Minh", year:"numeric",month:"2-digit",day:"2-digit"}).format(new Date());
  el("to-date").value = today; el("from-date").value = today.slice(0, 8) + "01";
  window.addEventListener("pagehide", logout);
})();
