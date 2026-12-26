// 发现精彩（广发）：mPaaS 网关 mgw.htm 里只截开屏资源下发 operation-type，其余请求原样放行。
// 2026-12-26 抓包 626/628/629：开屏素材 URL 已缓存，App 不再请求 popupads 图片，
// 开屏仍由网关的 alipay.client.getUnionResource 配置驱动；该 op 返回 204 后开屏图消失（可能残留数秒空等待）。
(function () {
  const req = $request || {};
  const headers = req.headers || {};
  let op = "";
  Object.keys(headers).some(function (k) {
    if (k.toLowerCase() === "operation-type") { op = String(headers[k] || ""); return true; }
    return false;
  });
  if (op === "alipay.client.getUnionResource") {
    return $done({
      response: {
        status: 204,
        headers: { "Content-Type": "text/plain; charset=utf-8" },
        body: "",
      },
    });
  }
  return $done({});
})();
