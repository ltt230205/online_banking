/* Run the actual Postman collection; save reports without credentials or tokens. */
const fs = require('node:fs');
const path = require('node:path');
const newman = require('../../../.venv/postman-runner/node_modules/newman');

const postmanDir = path.resolve(__dirname, '../../../docs/postman');
const environment = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const metadata = JSON.parse(fs.readFileSync(process.argv[3], 'utf8'));
const resultDir = path.join(postmanDir, 'results');
fs.mkdirSync(resultDir, { recursive: true });
// Numeric ids and RQ job UUIDs both map to {id}.
const normalize = value => new URL(value).pathname.replace(/\/(\d+|[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})(?=\/|$)/gi, '/{id}');
const safeError = error => String(error || '').replace(/eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+/g, '[TOKEN]');
const collectionPath = path.join(postmanDir, 'online_banking.postman_collection.json');
const expectedRequests = JSON.parse(fs.readFileSync(collectionPath, 'utf8')).item.reduce((n, folder) => n + folder.item.length, 0);
const escape = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));

newman.run({
    collection: collectionPath,
    environment, reporters: ['cli'], bail: true, timeoutRequest: 20000,
    reporter: { cli: { noBanner: true } },
}, (error, summary) => {
    if (!summary) { console.error(safeError(error)); process.exitCode = 1; return; }
    const executions = summary.run.executions.map(execution => {
        const assertions = (execution.assertions || []).map(assertion => ({
            name: assertion.assertion, passed: !assertion.error && !assertion.skipped,
            error: assertion.error ? safeError(assertion.error.message) : null,
        }));
        const expected = Number(assertions[0]?.name.match(/^HTTP (\d+)$/)?.[1]) || null;
        return {
            name: execution.item.name, method: execution.request.method,
            path: normalize(execution.request.url.toString()),
            expected, actual: execution.response?.code ?? null,
            milliseconds: execution.response?.responseTime ?? null,
            passed: execution.response?.code === expected && assertions.every(a => a.passed), assertions,
        };
    });
    const successful = new Set(executions.filter(e => e.passed && e.actual >= 200 && e.actual < 300)
        .map(e => `${e.method} ${e.path}`));
    const missing = metadata.operations.filter(op => !successful.has(`${op.method} ${op.path}`));
    const proof = {};
    for (const execution of summary.run.executions) {
        if (['14 Source balance before', '58 Final source balance', '45 Internal destination balance', '59 Final destination balance'].includes(execution.item.name)) {
            try { proof[execution.item.name] = JSON.parse(execution.response.stream.toString()).balance; }
            catch { /* A failed response is already represented in the request result. */ }
        }
    }
    const failures = summary.run.failures.map(failure => ({
        name: failure.source?.name || failure.at,
        message: safeError(failure.error?.message),
    }));
    if (error) failures.push({ name: 'Runtime', message: safeError(error.message) });
    const report = {
        ...metadata, runner: `Newman ${require('../../../.venv/postman-runner/node_modules/newman/package.json').version}`,
        finished_at: new Date().toLocaleString('sv-SE', {timeZone: 'Asia/Bangkok'}).replace(' ', 'T') + '+07:00',
        passed: failures.length === 0 && missing.length === 0 && executions.length === expectedRequests && executions.every(e => e.passed),
        requests: { total: executions.length, passed: executions.filter(e => e.passed).length },
        assertions: { total: summary.run.stats.assertions.total, failed: summary.run.stats.assertions.failed },
        coverage: { total: metadata.operations.length, passed: metadata.operations.length - missing.length, missing },
        balance_checks: proof, failures, executions,
    };
    fs.writeFileSync(path.join(resultDir, 'latest.json'), JSON.stringify(report, null, 2) + '\n');
    const rows = executions.map(e => `<tr><td>${escape(e.name)}</td><td>${escape(e.method)} ${escape(e.path)}</td><td>${e.expected}</td><td>${e.actual}</td><td class="${e.passed?'ok':'bad'}">${e.passed?'PASS':'FAIL'}</td><td>${e.milliseconds} ms</td></tr>`).join('\n');
    const html = `<!doctype html><html lang="vi"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Online Banking API test</title>
<style>body{font:16px system-ui;background:#f4f7fb;color:#17243a;margin:32px auto;padding:0 24px;max-width:1200px}h1{font-size:30px}.card{background:white;padding:24px;border-radius:12px;margin-bottom:20px}.ok{color:#087743;font-weight:700}.bad{color:#b3261e;font-weight:700}table{width:100%;border-collapse:collapse;font-size:14px}td,th{padding:10px;text-align:left;border-bottom:1px solid #dce3ed}th{background:#eaf0f8}code{overflow-wrap:anywhere}pre{white-space:pre-wrap}</style>
<div class="card"><h1>Kiểm thử API Online Banking</h1><p class="${report.passed?'ok':'bad'}">${report.passed?'PASS':'FAIL'} — ${report.requests.passed}/${report.requests.total} request · ${report.coverage.passed}/${report.coverage.total} endpoint · ${report.assertions.total-report.assertions.failed}/${report.assertions.total} assertion</p><p>Chạy collection Postman bằng ${escape(report.runner)} tại ${escape(metadata.base_url)}.</p><p>Bắt đầu: ${escape(metadata.started_at)}. Schema: ${metadata.schema.business_tables} bảng, ${metadata.schema.columns} cột, ${metadata.schema.foreign_keys} khóa ngoại.</p></div>
<div class="card"><h2>Đối chiếu số dư</h2><pre>${escape(JSON.stringify(proof,null,2))}</pre><p>Ca kiểm thử gồm chuyển nội bộ 100.000 VND, liên ngân hàng mock 50.000 VND và hóa đơn riêng cho lượt chạy 275.000 VND. Các lỗi 400/401/403/404/409/422 là kết quả mong đợi của ca âm.</p></div>
<div class="card"><table><thead><tr><th>Request</th><th>API</th><th>Kỳ vọng</th><th>Thực tế</th><th>Kết quả</th><th>Thời gian</th></tr></thead><tbody>${rows}</tbody></table></div>
${failures.length?`<div class="card"><h2>Lỗi</h2><pre>${escape(JSON.stringify(failures,null,2))}</pre></div>`:''}</html>`;
    fs.writeFileSync(path.join(resultDir, 'latest.html'), html);
    const markdown = `# Kết quả kiểm thử Postman collection\n\nChạy bằng ${report.runner} tại ${metadata.base_url}. Bắt đầu ${metadata.started_at}.\n\n- Request: ${report.requests.passed}/${report.requests.total} đạt.\n- Endpoint: ${report.coverage.passed}/${report.coverage.total} đạt.\n- Assertion: ${report.assertions.total-report.assertions.failed}/${report.assertions.total} đạt.\n- Schema: ${metadata.schema.business_tables} bảng, ${metadata.schema.columns} cột, ${metadata.schema.foreign_keys} khóa ngoại.\n\nXem [báo cáo HTML](latest.html) và [JSON](latest.json). Báo cáo không lưu token, OTP, mật khẩu hoặc body đăng nhập.\n\n| Request | HTTP mong đợi | HTTP thực tế | Kết quả |\n|---|---:|---:|---|\n${executions.map(e=>`| ${e.name} | ${e.expected} | ${e.actual} | ${e.passed?'PASS':'FAIL'} |`).join('\n')}\n`;
    fs.writeFileSync(path.join(resultDir, 'latest.md'), markdown);
    console.log(`\nRESULT: ${report.requests.passed}/${report.requests.total} requests, ${report.coverage.passed}/${report.coverage.total} API operations, ${report.assertions.total-report.assertions.failed}/${report.assertions.total} assertions.`);
    console.log(`Report: ${path.join(resultDir, 'latest.html')}`);
    if (!report.passed) process.exitCode = 1;
});
