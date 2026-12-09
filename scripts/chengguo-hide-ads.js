// 橙果短剧隐藏广告位：拦掉广告 SDK 的 IP 后，ssp-feed-slot 仍按 aspect-ratio 撑出灰块，
// 全屏弹窗容器也留在 DOM 里。注入一条 CSS 让它们 display:none，正文与网格回流。
// ssp- = SSP 广告位，xqbj- = 弹窗组件，两者都是广告专用前缀，不会误伤站内卡片。
const CSS = '[class*="ssp-"],[class*="xqbj-"]{display:none!important}';
const MARK = 'chengguo-hide-ads';

const body = $response && $response.body;
if (body && body.indexOf('</head>') >= 0 && body.indexOf(MARK) < 0) {
  $done({ body: body.replace('</head>', '<style id="' + MARK + '">' + CSS + '</style></head>') });
} else {
  $done({});
}
