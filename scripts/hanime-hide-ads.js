// hanime1.me 隐藏广告位：拦掉 JuicyAds 等域后，广告位仍按内联样式撑出空盒
// （播放页 92px 高的横幅条、侧栏 160x160 方框）。注入一条 CSS 收掉，正文自动回流。
// 选择器全部是广告专用：ad-container / ad-scale / sidebar-ad / juicyads / sponsor-bg。
// #player-div-wrapper 那条是 JuicyAds 内联写死 height:92px 的容器，无 class 可用。
const CSS = '[class*="ad-container"],[class*="ad-scale"],[class*="sidebar-ad"],[class*="juicyads"],[class*="sponsor-bg"],iframe[src*="bluetrafficstream"],iframe[src*="mnaspm"],[id*="jads"],#player-div-wrapper > div[style*="height: 92px"]{display:none!important}';
const MARK = 'hanime-hide-ads';

const body = $response && $response.body;
if (body && body.indexOf('</head>') >= 0 && body.indexOf(MARK) < 0) {
  $done({ body: body.replace('</head>', '<style id="' + MARK + '">' + CSS + '</style></head>') });
} else {
  $done({});
}
