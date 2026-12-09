// jable.tv 隐藏广告位：域名拦完后广告位会留下按 inline style 撑开的空 div / iframe，
// 注入一条 CSS 让它们 display:none，父容器塌陷，正文与网格回流，不留空白框。
// 侧栏广告卡用 :has() 按「卡片里的链接指向站外」判定，站点换联盟域也不用改选择器。
const CSS = '[data-adxad-v3],iframe.na,iframe[src*="labadena"],iframe[src*="mnaspm"],iframe[src*="magsrv"],.text-sponsor,.plyr__ads,.msg-native-widget,.right-sidebar .row > div:has(> div a[href]:not([href*="jable.tv"])){display:none!important}';
const MARK = 'jable-hide-ads';

let body = $response && $response.body;
if (body && body.indexOf('</head>') >= 0 && body.indexOf(MARK) < 0) {
  $done({ body: body.replace('</head>', '<style id="' + MARK + '">' + CSS + '</style></head>') });
} else {
  $done({});
}
