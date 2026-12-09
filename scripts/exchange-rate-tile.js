// Stash Tile：① 1 单位外币 = 多少 CNY，一币一行
// 接口：open.er-api.com/v6/latest/USD（无 Key，每日刷新一次）
//
// 换行能不能用：能。磁贴的 content 支持多行文本，用真正的换行符即可
// （qsoyq/stash 的 currency-exchange-rate 就是模板字符串里直接换行）。
// 之前挤成一行不是磁贴的限制，是 jsDelivr @main 缓存让客户端一直跑旧脚本。
//
// 为什么以 USD 为基：er-api 免费版只给 base_code=USD，换基是纯除法（CNY/X）。

const API = 'https://open.er-api.com/v6/latest/USD';
const DEFAULT_CURRENCIES = 'USD,JPY,EUR,HKD';

function pick() {
  const raw = (typeof $argument === 'string' && $argument) || DEFAULT_CURRENCIES;
  return raw.split(',').map((s) => s.trim().toUpperCase()).filter(Boolean);
}

// JPY 用固定 2 位小数会变成 0.04（丢精度），USD 用 6 位纯噪音。按量级切。
function fmt(v) {
  if (v >= 100) return v.toFixed(2);
  if (v >= 1) return v.toFixed(4);
  return v.toPrecision(4);
}

// 返回 { lines, at }。at 是数据源日期，用来一眼看出是不是陈旧报价。
function render(data) {
  const rates = (data && data.rates) || {};
  const cny = rates.CNY;
  if (typeof cny !== 'number') return null;
  const lines = [];
  for (const code of pick()) {
    if (code === 'CNY') continue;
    const r = rates[code];
    if (typeof r !== 'number' || r <= 0) continue;
    lines.push(`${code} ${fmt(cny / r)}`);
  }
  if (!lines.length) return null;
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
