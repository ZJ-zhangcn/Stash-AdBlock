/*
 * 网易云音乐 Cookie 自动捕获（Loon http-request，挂在 interface3.music.163.com）
 * 打开 App 会并发几十条请求，每条都带同一份 Cookie；所以写入去重 + 通知限流（10 分钟一次）。
 * 没有开关：Cookie 失效后只要用 App 登录一次，这里就自动换成新的。
 */
var __lastNotify = 0;
(function () {
  var h = $request.headers || {};
  var ck = '';
  Object.keys(h).forEach(function (k) { if (k.toLowerCase() === 'cookie') ck = h[k]; });
  if (!ck || ck.indexOf('MUSIC_U=') < 0) return;

  var old = $persistentStore.read('netease_cookie') || '';
  if (old === ck) return;
  $persistentStore.write(ck, 'netease_cookie');
  $persistentStore.write('v5 ' + new Date().toISOString(), 'netease_cookie_ver');
  console.log('[netease-cookie] 已更新 Cookie，长度 ' + ck.length);

  var now = Date.now();
  if (now - __lastNotify < 600000) return;
  var prev = Number($persistentStore.read('netease_cookie_notify_at') || 0);
  if (now - prev < 600000) return;
  __lastNotify = now;
  $persistentStore.write(String(now), 'netease_cookie_notify_at');
  try {
    if (typeof $notification !== 'undefined' && $notification.post) {
      $notification.post('网易云音乐 Cookie 捕获', '已更新登录 Cookie', '长度 ' + ck.length + '，每日打卡可直接用');
    }
  } catch (e) {}
})();
$done({});
