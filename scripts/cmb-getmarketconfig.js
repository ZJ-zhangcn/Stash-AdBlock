// 招商银行 getmarketconfig 响应脚本：只关开屏位 MarketingPage 及对应曝光列表，浮窗/节日/App 内配置原样保留。
// 响应体可能是 JSON，也可能是 URL 编码后的 JSON（%7B…），两种都处理；解析失败原样返回。
(function () {
  const raw = $response.body;
  if (typeof raw !== "string") return $done({});

  let text = raw;
  let encoded = false;
  if (/%7B/i.test(text) || /%22MarketingPage%22/i.test(text)) {
    try { text = decodeURIComponent(text); encoded = true; } catch (e) { return $done({}); }
  }

  let obj;
  try { obj = JSON.parse(text); } catch (e) { return $done({}); }

  const page = obj && obj.MarketingPage;
  if (!page || typeof page !== "object") return $done({});

  page.Enable = false;
  page.ImageInfo = [];
  const log = obj.RcmCommonLog;
  if (log && Array.isArray(log.MarketingPage)) log.MarketingPage = [];

  const out = JSON.stringify(obj);
  $done({ body: encoded ? encodeURIComponent(out) : out });
})();
