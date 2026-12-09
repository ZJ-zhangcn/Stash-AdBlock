// Stash Tile：1 单位外币 = 多少 CNY，一币一行
// 接口：open.er-api.com/v6/latest/USD（无 Key，每日刷新一次）
//
// 币种开关：磁贴本身没有可点控件（点击只是打开 url），
// 所以开关做成覆写参数（arguments: type: switch），Stash 会生成表单，
// 表单值拼进 argument 传进来。脚本只负责解析。
// 排版：content 是比例字体，只把金额 padStart 到同宽让 ¥ 竖着对齐，
// 靠国旗 emoji 做视觉锚点，不追求真等宽表格。
// 为什么以 USD 为基：er-api 免费版只给 base_code=USD，换基是纯除法（CNY/X）。

const API = 'https://open.er-api.com/v6/latest/USD';
const DEFAULT_CURRENCIES = 'USD JPY EUR HKD';

// 开关能开的币种全集。没列到的走默认 💱，不为一个币种去查表。
const FLAGS = {
  USD: '🇺🇸', JPY: '🇯🇵', EUR: '🇪🇺', HKD: '🇭🇰', GBP: '🇬🇧',
  KRW: '🇰🇷', AUD: '🇦🇺', CAD: '🇨🇦', SGD: '🇸🇬', TWD: '🇹🇼',
  THB: '🇹🇭', MYR: '🇲🇾', RUB: '🇷🇺', CHF: '🇨🇭', NZD: '🇳🇿',
};

// 返回「要显示的币种列表」，三种写法混用都行：
//   USD,JPY                        直接列（旧写法仍兼容）
//   USD=true,JPY=false             开关式，覆写参数表单生成的就是这个
//   ALL -KRW                       全表减去某几个
// 关掉的优先级高于打开。
function pick() {
  const raw = typeof $argument === 'string' ? $argument : DEFAULT_CURRENCIES;
  const on = [];
  const off = new Set();
  for (const tok of raw.split(/[\s,]+/).map((s) => s.trim()).filter(Boolean)) {
    const kv = tok.match(/^([A-Za-z]{3})=(\S*)$/);
    if (kv) {
      const code = kv[1].toUpperCase();
      const v = kv[2].toLowerCase();
      if (v === 'false' || v === '0' || v === 'off' || v === 'no') off.add(code);
      else on.push(code);
      continue;
    }
    const t = tok.toUpperCase();
    if (t === 'ALL') { on.push(...Object.keys(FLAGS)); continue; }
    if (t[0] === '-' || t[0] === '!') off.add(t.slice(1));
    else on.push(t);
  }
  return [...new Set(on)].filter((c) => c !== 'CNY' && !off.has(c));
}

// 小额币种用固定小数会变成 0.04（丢精度），USD 用 6 位纯噪音。按量级切。
function fmt(v) {
  if (v >= 1000) return v.toFixed(0);
  if (v >= 100) return v.toFixed(2);
  if (v >= 1) return v.toFixed(4);
  return v.toPrecision(4);
}

// 返回 { lines, at }。at 是数据源日期，一眼看出是不是陈旧报价。
// codes 省略时按 $argument 现算，测试和回调都走同一条路。
function render(data, codes) {
  const rates = (data && data.rates) || {};
  const cny = rates.CNY;
  if (typeof cny !== 'number') return null;

  const rows = [];
  for (const code of codes || pick()) {
    const r = rates[code];
    if (typeof r !== 'number' || r <= 0) continue;
    rows.push({ code, value: fmt(cny / r) });
  }
  if (!rows.length) return null;

  // 金额右对齐到同宽，¥ 才会竖着对齐
  const width = Math.max(...rows.map((o) => o.value.length));
  const lines = rows.map((o) =>
    `${FLAGS[o.code] || '💱'} ${o.code} ¥${o.value.padStart(width)}`);

  return { lines, at: data.time_last_update_utc || '' };
}

$httpClient.get(API, (err, resp, body) => {
  if (err || !body) return $done({});           // 拉不到保留上次显示
  let data;
  try { data = JSON.parse(body); } catch (e) { return $done({}); }
  const codes = pick();
  // 全关掉时给个提示，不要拿旧列表冒充当前配置
  if (!codes.length) return $done({ title: '汇率 → CNY', content: '\n未选币种\n' });
  const out = render(data, codes);
  if (!out) return $done({});                   // 币种全不认识就不写脏数据
  // 首尾各留一个换行，和磁贴内边距对齐，视觉上不贴边
  $done({
    title: '汇率 → CNY',
    content: `\n${out.lines.join('\n')}\n`,
    icon: 'yensign.circle',
    backgroundColor: '#1B5E20',
  });
});
