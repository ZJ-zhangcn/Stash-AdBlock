/*
 * 网易云音乐 Cookie 捕获（Loon http-request）
 * 开关就是这个插件在 Loon 插件页的启停：打开后打开一次网易云音乐，就会把请求头里的 Cookie
 * 写进持久存储 netease_cookie，供「网易云音乐每日打卡」定时脚本使用。
 * 只在 Cookie 里含 MUSIC_U 时才写，避免把未登录态覆盖上去。
 */
var h = $request.headers || {};
var ck = '';
Object.keys(h).forEach(function (k) { if (k.toLowerCase() === 'cookie') ck = h[k]; });
if (ck && ck.indexOf('MUSIC_U=') >= 0) {
  $persistentStore.write(ck, 'netease_cookie');
  console.log('[netease-cookie] 已更新 Cookie，长度 ' + ck.length);
}
$done({});
