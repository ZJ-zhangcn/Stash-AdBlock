// Stash Tile：① 1 单位外币 = 多少 CNY，一币一行
// 接口：open.er-api.com/v6/latest/USD（无 Key，每日刷新一次）
//
// 换行能不能用：能。content 支持多行文本，真换行符即可
// （qsoyq/stash 的 currency-exchange-rate 就是模板字符串里直接换行）。
// 之前挤成一行不是磁贴限制，是 jsDelivr @main 缓存让客户端跑旧脚本。
//
// 排版：磁贴 content 用系统比例字体，空格对不齐小数点。
// 所以只把金额 padStart 到同宽让 ¥ 竖着对齐，靠国旗 emoji 做视觉锚点，
// 不追求真等宽表格。
//
// 为什么以 USD 为基：er-api 免费版只给 base_code=USD，换基是纯除法（CNY/X）。

const API = 'https://open.er-api.com/v6/latest/USD';
const DEFAULT_CURRENCIES = 'USD,JPY,EUR,HKD';

// 常看币种的国旗。没列到的走默认 💱，不为一个币种去查表。
const FLAGS = {
  USD: '🇺🇸', JPY: '🇯🇵', EUR: '🇪🇺', HKD: '🇭🇰', GBP: '🇬🇧',
  KRW: '🇰🇷', AUD: '🇦🇺', CAD: '🇨🇦', SGD: '🇸🇬', TWD: '🇹🇼',
  THB: '🇹🇭', MYR: '🇲🇾', RUB: '🇷🇺', CHF: '🇨🇭', NZD: '🇳🇿',
};

function pick() {
  const raw = (typeof $argument === 'string' && $argument) || DEFAULT_CURRENCIES;
  return raw.split(',').map((s) => s.trim().toUpperCase()).filter(Boolean);
}

// 小额币种用固定小数会变成 0.04（丢精度），USD 用 6 位纯噪音。按量级切。
function fmt(v) {
  if (v >= 1000) return v.toFixed(0);
  if (v >= 100) return v.toFixed(2);
  if (v >= 1) return v.toFixed(4);
  return v.toPrecision(4);
}

// 返回 { lines, at }。at 是数据源日期，一眼看出是不是陈旧报价。
function render(data) {
  const rates = (data && data.rates) || {};
  const cny = rates.CNY;
  if (typeof cny !== 'number') return null;

  const rows = [];
  for (const code of pick()) {
    if (code === 'CNY') continue;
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
  const out = render(data);
  if (!out) return $done({});                   // 币种全不认识就不写脏数据
  // 首尾各留一个换行，和磁贴内边距对齐，视觉上不贴边
  $done({
    title: '汇率 → CNY',
    content: `\n${out.lines.join('\n')}\n`,
    icon: 'yensign.circle',
    backgroundColor: '#1B5E20',
  });
});
