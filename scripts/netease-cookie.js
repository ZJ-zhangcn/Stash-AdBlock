/*
 * 网易云音乐 Cookie 自动捕获（Loon http-request，挂在 interface3.music.163.com）
 * 同一次启动里各请求的 Cookie 长度并不一样（有的少几个字段），所以身份只看 MUSIC_U 的值：
 * MUSIC_U 变了才写 + 通知（10 分钟最多一条）；MUSIC_U 没变只把更长的 Cookie 存下来，不通知。
 */
var __lastNotify = 0;
(function () {
  var h = $request.headers || {};
  var ck = '';
  Object.keys(h).forEach(function (k) { if (k.toLowerCase() === 'cookie') ck = h[k]; });
  if (!ck) return;
  var m = ck.match(/(?:^|;\s*)MUSIC_U=([^;]+)/);
  if (!m) return;
  var key = m[1];
  var oldKey = $persistentStore.read('netease_cookie_key') || '';
  var oldCk = $persistentStore.read('netease_cookie') || '';

  if (key === oldKey) {
    if (ck.length > oldCk.length) $persistentStore.write(ck, 'netease_cookie');
    return;
  }
  $persistentStore.write(ck, 'netease_cookie');
  $persistentStore.write(key, 'netease_cookie_key');
  $persistentStore.write('v6 ' + new Date().toISOString(), 'netease_cookie_ver');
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
