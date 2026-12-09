// 用真实接口跑一遍 render 逻辑，不做 mock。
// 跑法：node scripts/test_exchange_rate_tile.js
const assert = require('assert');
const path = require('path');
const fs = require('fs');

// 把脚本里的 render/fmt/pick 抽出来跑（脚本本身依赖 Stash 的 $httpClient/$done）
const src = fs.readFileSync(path.join(__dirname, 'exchange-rate-tile.js'), 'utf8');
const body = src.replace(/\$httpClient\.get\([\s\S]*$/, '');
const ctx = {};
new Function('$argument', 'module', body + '\nmodule.exports={render,fmt,pick};')(ctx, { set exports(v){ ctx.api = v; } });
const { render, fmt } = ctx.api;

(async () => {
  const r = await fetch('https://open.er-api.com/v6/latest/USD');
  const data = await r.json();
  assert.strictEqual(data.result, 'success', '接口返回非 success');

  const out = render(data);
  assert.ok(out, 'render 返回空');
  console.log('content:', out);

  // 一个币种一行
  const lines = out.split('\n');
  assert.strictEqual(lines.length, 3, `默认 3 个币种应 3 行，实际 ${lines.length}: ${JSON.stringify(out)}`);
  assert.match(lines[0], /^USD \d+\.\d+$/, 'USD 格式不对');
  assert.match(lines[1], /^JPY \d+\.\d+$/, 'JPY 格式不对');
  assert.match(lines[2], /^EUR \d+\.\d+$/, 'EUR 格式不对');
  assert.ok(!out.includes(' · '), '不应再用 · 单行分隔');

  // 数量级自检：1 USD 应该是个位数 CNY，1 JPY 应该远小于 1
  const cny = data.rates.CNY, jpy = data.rates.JPY;
  assert.ok(cny / jpy < 0.2, 'JPY 单价值异常');
  assert.ok(cny > 1 && cny < 20, 'USD 单价值异常: ' + cny);

  // 缺币种不能编数据
  assert.strictEqual(render({ rates: {} }), null, '缺 CNY 应返回 null');
  assert.strictEqual(render({ rates: { CNY: 7, CNYJUNK: 1 } }), null, '未知币应返回 null');
  assert.strictEqual(render(null), null, 'null 输入应返回 null');

  console.log('ok  exchange-rate-tile');
})().catch((e) => { console.error(e.message); process.exit(1); });
