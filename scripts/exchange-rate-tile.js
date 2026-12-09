// Stash Tile：1 单位外币 = 多少 CNY（一个磁贴一个币种）
// 接口：open.er-api.com/v6/latest/USD（无 Key，每日刷新一次）
//
// 为什么不把多个币种塞一个磁贴：磁贴的 content 是单行文本控件，
// \n 会被压成空格或直接吞掉，表现为「全挤在一行」。
// 一个币种一个磁贴，标题写币种名，content 只放数字 —— 不依赖任何换行行为。
//
// 为什么以 USD 为基：er-api 免费版只给 base_code=USD，
// 换基是纯除法（CNY/X），为省一次请求没必要。

const API = 'https://open.er-api.com/v6/latest/USD';
const DEFAULT_CURRENCY = 'USD';

function pick() {
  const raw = (typeof $argument === 'string' && $argument) || DEFAULT_CURRENCY;
  return raw.split(',')[0].trim().toUpperCase() || DEFAULT_CURRENCY;
}

// JPY 用固定小数会变成 0.04（丢精度），USD 用 6 位小数纯噪音。按量级切。
function fmt(v) {
  if (v >= 100) return v.toFixed(1);
  if (v >= 1) return v.toFixed(4);
  return v.toPrecision(4);
}

function render(data, code) {
  const rates = (data && data.rates) || {};
  const cny = rates.CNY;
  const r = rates[code];
  if (typeof cny !== 'number' || typeof r !== 'number' || r <= 0) return null;
  return fmt(cny / r);
}

const code = pick();

$httpClient.get(API, (err, resp, body) => {
  if (err || !body) return $done({});           // 拉不到保留上次显示
  let data;
  try { data = JSON.parse(body); } catch (e) { return $done({}); }
  const content = render(data, code);
  if (!content) return $done({});               // 币种不存在就不写脏数据
  $done({ content });
});
