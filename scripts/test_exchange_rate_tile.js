// 用真实接口验证 render，不做 mock。
// 跑法：node scripts/test_exchange_rate_tile.js
const assert = require('assert');
const path = require('path');
const fs = require('fs');

// 抽出脚本里的纯函数（脚本本体依赖 Stash 的 $httpClient/$done/$argument）
const src = fs.readFileSync(path.join(__dirname, 'exchange-rate-tile.js'), 'utf8');
const pure = src.replace(/\$httpClient\.get\([\s\S]*$/, '');
const mod = {};
new Function('module', pure + '\nmodule.exports={render,fmt,pick};')(mod);
const { render, fmt, pick } = mod.exports;

(async () => {
  const r = await fetch('https://open.er-api.com/v6/latest/USD');
  const data = await r.json();
  assert.strictEqual(data.result, 'success', '接口返回非 success');
  const { CNY, JPY, EUR } = data.rates;
  assert.ok(CNY > 1 && CNY < 20, 'USD 单价值异常: ' + CNY);

  // 单币种：content 只有一个数字，不带币种前缀、不带分隔符（标题已写币种）
  // 期望值统一是「1 单位该币 = 多少 CNY」= CNY / rate
  for (const code of ['USD', 'JPY', 'EUR', 'HKD']) {
    const v = render(data, code);
    const want = CNY / data.rates[code];
    assert.ok(v, `${code} 渲染为空`);
    assert.match(v, /^\d+(\.\d+)?(e[-+]\d+)?$/, `${code} 应只输出数字，实际 ${v}`);
    assert.ok(Math.abs(parseFloat(v) - want) / want < 0.001, `${code} 数值偏离: ${v} vs ${want}`);
    console.log(`${code}: ${v}  (期望 ${want})`);
  }

  // 数量级边界：JPY 用有效数字，USD/EUR 用 4 位小数
  assert.strictEqual(fmt(160.66), '160.7', '≥100 应 1 位小数');
  assert.strictEqual(fmt(6.6849), '6.6849', '≥1 应 4 位小数');
  assert.strictEqual(fmt(0.0416102), '0.04161', '<1 应用 4 位有效数字');

  // argument 优先、逗号串只取第一个（防止老覆写配置残留导致串币种）
  process.env.NOOP = '';
  const ctx = {};
  new Function('$argument', 'module', pure + '\nmodule.exports={pick};')(undefined, { set exports(v) { ctx.p = v.pick; } });
  assert.strictEqual(ctx.p(), 'USD', '$argument 缺省应为 USD');

  const ctx2 = {};
  new Function('$argument', 'module', pure + '\nmodule.exports={pick};')(' jpy ', { set exports(v) { ctx2.p = v.pick; } });
  assert.strictEqual(ctx2.p(), 'JPY', '$argument 应 trim + 大写');

  const ctx3 = {};
  new Function('$argument', 'module', pure + '\nmodule.exports={pick};')('USD,JPY,EUR,HKD', { set exports(v) { ctx3.p = v.pick; } });
  assert.strictEqual(ctx3.p(), 'USD', '逗号串应只取第一个，不退回多币种拼接');

  // 缺数据不能编
  assert.strictEqual(render({ rates: {} }, 'USD'), null, '缺 CNY 应返回 null');
  assert.strictEqual(render({ rates: { CNY: 7 } }, 'XXX'), null, '未知币应返回 null');
  assert.strictEqual(render(null, 'USD'), null, 'null 输入应返回 null');
  assert.strictEqual(render({ rates: { CNY: 7, USD: 0 } }, 'USD'), null, '汇率为 0 应返回 null');

  console.log('ok  exchange-rate-tile');
})().catch((e) => { console.error(e.message); process.exit(1); });
