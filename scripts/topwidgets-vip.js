// Top Widgets⁺ VIP 判定试水版（Stash http-response 脚本）。
// 只改这几类字段（来自 3.0.5 脱壳二进制的 Swift 类型字段表）：
//   Vip{ ... vipExpireTime, isValid }            → isValid=true，到期时间推远
//   SettingMembershipCardState{ isVIP, expirationTimestamp }
//   MembershipItem{ isVip, expirationDate }
//   LoginModel{ isVIP } / MaxBanner{ hasSubscribedVIP }
// 风险：api.topwidgets.com 的响应带 X-Signature，二进制里有
// ResponseSignatureContainer{requestSignature, body} / NetworkingSignatureError。
// 若 App 真校验响应签名，本脚本只改 body 改不了签名 → 表现为 App 报错或状态不变。
(function () {
  const body = $response && $response.body;
  if (!body) return $done({});

  let root;
  try { root = JSON.parse(body); } catch (e) { return $done({}); }

  const BOOL = { isValid: 1, isVIP: 1, isVip: 1, hasSubscribedVIP: 1 };
  const DATE = { vipExpireTime: 1, expirationTimestamp: 1, expirationDate: 1 };

  function far(v) {
    if (typeof v === 'number') return v > 1e12 ? 4102444800000 : 4102444800;
    if (typeof v === 'string') {
      return /^\d{4}-\d{2}-\d{2}/.test(v)
        ? v.replace(/^\d{4}-\d{2}-\d{2}/, '2099-12-31')
        : '2099-12-31 23:59:59';
    }
    return v;
  }

  // ponytail: 整棵 JSON 递归，不挑路径；只认上面两张表里的键名，别的字段不碰。
  (function walk(x) {
    if (!x || typeof x !== 'object') return;
    for (const k of Object.keys(x)) {
      const v = x[k];
      if (BOOL[k] && typeof v === 'boolean') x[k] = true;
      else if (DATE[k] && (typeof v === 'string' || typeof v === 'number')) x[k] = far(v);
      else walk(v);
    }
  })(root);

  $done({ body: JSON.stringify(root) });
})();
