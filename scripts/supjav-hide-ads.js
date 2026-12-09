// supjav.com 隐藏广告位：广告全走第三方联盟 iframe，拦掉请求后广告位仍按
// iframe 尺寸（728x90 / 300x250 / 页尾条）撑出空框。注入一条 CSS 收掉。
// 四个广告位共用 class 前缀 movv-ad（.movv-ad.ad_1_1 ~ ad_3_4），无稳定 id。
const CSS = '[class*="movv-ad"]{display:none!important}';
const MARK = 'supjav-hide-ads';

const body = $response && $response.body;
if (body && body.indexOf('</head>') >= 0 && body.indexOf(MARK) < 0) {
  $done({ body: body.replace('</head>', '<style id="' + MARK + '">' + CSS + '</style></head>') });
} else {
  $done({});
}
