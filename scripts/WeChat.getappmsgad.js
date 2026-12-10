// 公众号文章广告位：清空 advertisement_info / advertisement_num。
// 字段口径来自 chxm1023 的 wxgzhad.js（只加 try/catch，逻辑不变）。
try {
  const o = JSON.parse($response.body);
  o.advertisement_num = 0;
  o.advertisement_info = [];
  $done({ body: JSON.stringify(o) });
} catch (e) {
  $done({});
}
