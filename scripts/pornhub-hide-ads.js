// pornhub 隐藏广告位：广告接口和广告域名都拦掉后，DOM 里会剩空槽，
// 注入一条 CSS 让它们 display:none，网格自动回流，不留空白格子。
// 顺带关掉站内的「检测到 Adblock，请关闭」提示条。
const CSS = '.js_promoItem,.adsbytrafficjunky,.adsRemoveButtonWrapper,dcgbb.alpha,#abAlert,#js-abContainterMain{display:none!important}';
const MARK = 'pornhub-hide-ads';

let body = $response && $response.body;
if (body && body.indexOf('</head>') >= 0 && body.indexOf(MARK) < 0) {
  $done({ body: body.replace('</head>', '<style id="' + MARK + '">' + CSS + '</style></head>') });
} else {
  $done({});
}
