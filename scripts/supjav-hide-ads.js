// supjav.com：三层收口。
// 1) CSS —— 广告位拦掉后仍按 iframe 尺寸撑出空框（728x90/300x250/页尾条），
//    四个槽共用 class 前缀 movv-ad，无稳定 id，前缀是唯一锚点。
// 2) 剥第三方 <script src> —— 弹窗是 40fx.djsalcbhew47.lol/Ub4IIk3.js 里的
//    _openPopunderCR 调的 window.open，域名随机轮换，逐个拉黑永远追不完；
//    只保留 supjav.com 自身的脚本，广告 SDK 根本没机会加载。
// 3) window.open 白名单 —— 页面正文里还有内联 <script> 直接调 window.open
//    （ad_3_4 的 LCBanner），src 剥离管不到，用运行时守卫兜住。
const CSS = '[class*="movv-ad"]{display:none!important}';
const MARK = 'supjav-hide-ads';

// 只认本站域，其余一律拦。www.googletagmanager.com 是站点统计，留着不影响广告。
const GUARD = '<script id="supjav-guard">(function(){'
  + 'var OK=/^(?:[a-z0-9-]+\\.)*supjav\\.com$/i;'
  + 'var o=window.open;'
  + 'window.open=function(u){var h="";try{h=new URL(String(u||""),location.href).host;}catch(e){}'
  + 'if(!OK.test(h)){return null;}return o.apply(window,arguments);};'
  + '})();<\/script>';

function stripThirdPartyScripts(html) {
  return html.replace(
    /<script\b[^>]*\bsrc=["']([^"']+)["'][^>]*>\s*<\/script>/gi,
    function (tag, src) {
      var abs = src.indexOf('//') === 0 ? 'https:' + src : (/^https?:/i.test(src) ? src : '');
      if (!abs) return tag;                  // 相对路径 = 本站脚本，保留
      var host = '';
      try { host = new URL(abs).host; } catch (e) { return tag; }
      if (/(^|\.)supjav\.com$/i.test(host)) return tag;
      if (host === 'www.googletagmanager.com') return tag;
      if (host === 'challenges.cloudflare.com') return tag;  // 人机验证，剥了整站打不开
      return '<!-- stripped ' + host + ' -->';
    }
  );
}

const body = $response && $response.body;
if (body && body.indexOf('</head>') >= 0 && body.indexOf(MARK) < 0) {
  var out = stripThirdPartyScripts(body);
  out = out.replace('</head>',
    '<style id="' + MARK + '">' + CSS + '</style>' + GUARD + '</head>');
  $done({ body: out });
} else {
  $done({});
}
