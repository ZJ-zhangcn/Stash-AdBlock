/*
 * 网易云音乐 Cookie 捕获（Loon http-request，同一插件的开关项 cookie_capture）
 * 开关打开时：打开一次网易云音乐，就把请求头里的 Cookie 写进持久存储 netease_cookie，
 * 供同一插件的「每日打卡」定时脚本使用。只在 Cookie 含 MUSIC_U 时写，避免未登录态覆盖。
 */
var on = false;
(function () {
  var a = typeof $argument === 'undefined' ? null : $argument;
  if (!a) return;
  if (typeof a === 'object') {
    var v = Array.isArray(a) ? a[0] : a.cookie_capture;
    on = v === true || v === 'true' || v === 1 || v === '1';
  } else if (typeof a === 'string') {
    on = /(^|[=&"])cookie_capture["']?\s*[=:]\s*["']?(true|1)/i.test(a) || /^\s*\[?\s*["']?(true|1)/i.test(a);
  }
})();
try { $persistentStore.write('on=' + on + ' arg=' + String(typeof $argument === 'undefined' ? 'undefined' : JSON.stringify($argument)).slice(0, 160), 'netease_cookie_dbg') } catch (e) {}
console.log('[netease-cookie] run on=' + on + ' arg=' + String(typeof $argument === 'undefined' ? 'undefined' : JSON.stringify($argument)).slice(0, 120) + ' notif=' + typeof $notification);
if (on) {
  var h = $request.headers || {};
  var ck = '';
  Object.keys(h).forEach(function (k) { if (k.toLowerCase() === 'cookie') ck = h[k]; });
  if (ck && ck.indexOf('MUSIC_U=') >= 0) {
    $persistentStore.write(ck, 'netease_cookie');
    $persistentStore.write('v2 ' + new Date().toISOString(), 'netease_cookie_ver');
    console.log('[netease-cookie] 已更新 Cookie，长度 ' + ck.length);
    try { if (typeof $notification !== 'undefined' && $notification.post) { $notification.post('网易云音乐 Cookie 捕获', '已更新登录 Cookie', '长度 ' + ck.length + '，可把「捕获登录 Cookie」开关关掉了'); console.log('[netease-cookie] notified') } else { console.log('[netease-cookie] no $notification') } } catch (e) { console.log('[netease-cookie] notify err ' + e.message) }
  }
}
$done({});
