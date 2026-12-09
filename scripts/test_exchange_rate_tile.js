// 用真实接口验证 render，不做 mock。
// 跑法：node scripts/test_exchange_rate_tile.js
const assert = require('assert');
const path = require('path');
const fs = require('fs');

// 抽出脚本里的纯函数（脚本本体依赖 Stash 的 $httpClient/$done/$argument）
const src = fs.readFileSync(path.join(__dirname, 'exchange-rate-tile.js'), 'utf8');
const pure = src.replace(/\$httpClient\.get\([\s\S]*$/, '');

const FLAGS_SRC = src.match(/const FLAGS = \{[\s\S]*?\};/)[0];
const FLAGS = new Function(FLAGS_SRC + '\nreturn FLAGS;')();

function load(arg) {
  const mod = {};
  new Function('$argument', 'module', pure + '\nmodule.exports={render,fmt,pick};')(arg, mod);
  return mod.exports;
}

(async () => {
  const r = await fetch('https://open.er-api.com/v6/latest/USD');
  const data = await r.json();
  assert.strictEqual(data.result, 'success', '接口返回非 success');
  const { CNY, JPY } = data.rates;
  assert.ok(CNY > 1 && CNY < 20, 'USD 单价值异常: ' + CNY);

  // 默认 argument（USD,JPY,EUR,HKD）：四个币种四行，每行「CODE 数字」
  const def = load(undefined);
  const out = def.render(data);
  assert.ok(out, 'render 返回空');
  assert.strictEqual(out.lines.length, 4, `默认应 4 行，实际 ${out.lines.length}: ${JSON.stringify(out.lines)}`);

  // 期望行形如 "🇺🇸 USD ¥  6.6849"：国旗 emoji + 空格 + 代码 + 空格 + ¥ + 右对齐金额
  out.lines.forEach((line) => {
    const m = line.match(/^(\S+) ([A-Z]{3}) ¥\s*([\d.]+(?:e[-+]\d+)?)$/);
    assert.ok(m, `行格式不对: ${JSON.stringify(line)}`);
    const [, flag, code, val] = m;
    assert.strictEqual(flag, FLAGS[code] || '💱', `${code} 国旗不对: ${flag}`);
    const want = CNY / data.rates[code];
    assert.ok(Math.abs(parseFloat(val) - want) / want < 0.005,
      `${code} 数值偏离: ${val} vs ${want}`);
    console.log(`  ${line}`);
  });

  // ¥ 必须竖着对齐（所有行长度一致）
  const lens = new Set(out.lines.map((l) => l.length));
  assert.strictEqual(lens.size, 1, `各行长度应一致以便 ¥ 对齐，实际 ${[...lens]}`);

  // 换行是核心：行之间必须是真 \n，不能是 · 或空格
  const joined = out.lines.join('\n');
  assert.ok(!joined.includes('·'), '不能再用 · 分隔');
  assert.strictEqual(joined.split('\n').length, 4, '四行之间必须是换行符');

  // argument 可配：换币种、去空格、大写
  const custom = load(' gbp , aud ');
  const o2 = custom.render(data);
  assert.strictEqual(o2.lines.length, 2, '自定义两币种应两行');
  assert.match(o2.lines[0], /^🇬🇧 GBP ¥/, '应 trim + 大写 GBP');
  assert.match(o2.lines[1], /^🇦🇺 AUD ¥/, '应 trim + 大写 AUD');

  // CNY 自己不该出现在列表里（1 CNY = 1 CNY 是噪音）
  const withCny = load('USD,CNY');
  const o3 = withCny.render(data);
  assert.strictEqual(o3.lines.length, 1, 'CNY 应被跳过');
  assert.match(o3.lines[0], / USD ¥/, 'CNY 应被跳过，只剩 USD');

  // 开关式：覆写参数表单拼出来的就是 `CODE=true CODE=false` 这种
  const sw = load('USD=true JPY=false EUR=true HKD=false GBP=false KRW=false');
  const o4 = sw.render(data);
  assert.deepStrictEqual(o4.lines.map((l) => l.split(' ')[1]), ['USD', 'EUR'],
    '只保留 true 的币种，false 的要关掉');
  assert.strictEqual(o4.lines.length, 2);
  // 开关值大小写/数字写法都算
  assert.deepStrictEqual(load('USD=1 JPY=0').pick(), ['USD'], '1/0 也应识别');
  assert.deepStrictEqual(load('USD=on JPY=off').pick(), ['USD'], 'on/off 也应识别');
  // 只写代码不写 = 仍然当打开（旧版覆写不用改就能升）
  assert.deepStrictEqual(load('USD JPY').pick(), ['USD', 'JPY'], '旧写法仍兼容');
  // 全关掉：pick 应为空，回调会显示「未选币种」
  assert.deepStrictEqual(load('USD=false JPY=false').pick(), [], '全关应为空');
  // ALL 展开全表，再减掉指定的
  const all = load('ALL -KRW').pick();
  assert.ok(all.length >= 14 && !all.includes('KRW'), 'ALL 应展开且排除 KRW');
  assert.ok(!all.includes('CNY'), 'ALL 也不该含 CNY');

  // 格式按量级：千级取整、百级 2 位、常规 4 位、小额 4 位有效数字
  assert.strictEqual(def.fmt(1234.5), '1235', '≥1000 应取整');
  assert.strictEqual(def.fmt(160.6618), '160.66', '≥100 应 2 位小数');
  assert.strictEqual(def.fmt(6.684937), '6.6849', '≥1 应 4 位小数');
  assert.strictEqual(def.fmt(0.04160874), '0.04161', '<1 应用 4 位有效数字');

  // 缺数据不能编
  assert.strictEqual(def.render({ rates: {} }), null, '缺 CNY 应返回 null');
  assert.strictEqual(def.render(null), null, 'null 输入应返回 null');
  const junk = load('XXX');
  assert.strictEqual(junk.render({ rates: { CNY: 7 } }), null, '未知币应返回 null');

  // 端到端：用真实 $done 载荷跑一遍完整脚本（$httpClient 打真接口）
  const full = src.replace(/^\/\/.*$/gm, '');
  const argLine = 'USD=true JPY=true EUR=false HKD=true GBP=false KRW=false AUD=false CAD=false SGD=false TWD=false THB=false MYR=false';
  const done = await new Promise((res, rej) => {
    const env = {
      $argument: argLine,
      $httpClient: { get: (u, cb) => fetch(u).then((r) => r.text()).then((b) => cb(null, { status: 200 }, b), rej) },
      $done: res,
    };
    new Function(...Object.keys(env), full)(...Object.values(env));
  });
  assert.strictEqual(done.title, '汇率 → CNY');
  assert.ok(done.content.startsWith('\n') && done.content.endsWith('\n'), 'content 首尾应有换行');
  const e2e = done.content.trim().split('\n');
  assert.deepStrictEqual(e2e.map((l) => l.split(' ')[1]), ['USD', 'JPY', 'HKD'],
    '端到端应只输出开着的三个币种: ' + JSON.stringify(e2e));
  console.log('  e2e:', JSON.stringify(e2e));

  // 数据源日期要带出来（陈旧报价一眼可见）
  assert.ok(typeof out.at === 'string', '应带出数据源更新时间');
  console.log('  数据源更新:', out.at);

  console.log('ok  exchange-rate-tile');
})().catch((e) => { console.error(e.message); process.exit(1); });
