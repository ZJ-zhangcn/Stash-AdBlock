// 京东 16.2+ 网关会按请求头协商响应加密（J-E-C / J-E-H）与字典压缩（dcb），
// 响应被加密或 dcb 压缩后，JD_remove_ads_v2.js 解析不到 JSON，广告字段原样放行。
// 请求侧删掉协商头，让服务端回退明文 JSON（与 Hey-sayiwanna JDPure v22 做法一致）。
const headers = Object.assign({}, $request.headers || {});
const drop = ['j-e-c', 'j-e-h', 'available-dictionary'];
let changed = false;
for (const key of Object.keys(headers)) {
  if (drop.indexOf(key.toLowerCase()) !== -1) {
    delete headers[key];
    changed = true;
  }
}
$done(changed ? { url: $request.url, headers } : {});
