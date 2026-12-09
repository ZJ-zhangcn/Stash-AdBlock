// Stash Tile：①额度 <币种> = 多少 CNY
// 接口：open.er-api.com/v6/latest/USD（无 Key，每日刷新，响应自带下次更新时间）
// 用法：tiles 里传 argument: 'USD,JPY,EUR,HKD'，不传默认这三个。
//
// 为什么以 USD 为基：er-api 免费版只给 base_code=USD，换基只是除法，
// 让接口少 300 次请求 / 多 300 个失败面，不值得。

const DEFAULT_CURRENCIES = 'USD,JPY,EUR';
const API = 'https://open.er-api.com/v6/latest/USD';

function pick() {
  const raw = (typeof $argument === 'string' && $argument) || DEFAULT_CURRENCIES;
  return raw.split(',').map((s) => s.trim().toUpperCase()).filter(Boolean);
}

// 1 单位外币 = 多少 CNY。rates 是「1 USD = rates[X] X」，所以 CNY/X。
// 小额币种（JPY/KRW）保留 4 位有效数字比固定小数更有用。
function fmt(v) {
  if (v >= 100) return v.toFixed(1);
  if (v >= 1) return v.toFixed(4);
  return v.toPrecision(4);
}

function render(data) {
  const rates = (data && data.rates) || {};
  const cny = rates.CNY;
  if (typeof cny !== 'number') return null;
  const parts = pick().map((code) => {
    if (code === 'CNY') return null;
    const r = rates[code];
    if (typeof r !== 'number' || r <= 0) return null;
    return `${code} ${fmt(cny / r)}`;
  }).filter(Boolean);
  // 一个币种一行：Stash 磁贴的 content 支持 \n 换行
  return parts.length ? parts.join('\n') : null;
}

$httpClient.get(API, (err, resp, body) => {
  if (err || !body) return $done({});           // 拉不到就保留上一次的显示
  let data;
  try { data = JSON.parse(body); } catch (e) { return $done({}); }
  const content = render(data);
  if (!content) return $done({});               // 字段不认识了也不显示脏数据
  $done({
    title: '汇率 → CNY',
    content,
    icon: 'yensign.circle',
    backgroundColor: '#1B5E20',
  });
});
