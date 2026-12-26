/*
 * 网易云音乐 Cookie 自动捕获（Loon http-request，挂在 interface3.music.163.com）
 * 每次带登录 Cookie 的请求都会比对持久存储：只有 Cookie 变了才写入并通知一次。
 * 所以不需要开关 —— Cookie 失效后只要用 App 登录一次，这里就自动换成新的。
 */
(function () {
  var h = $request.headers || {};
  var ck = '';
  Object.keys(h).forEach(function (k) { if (k.toLowerCase() === 'cookie') ck = h[k]; });
  if (!ck || ck.indexOf('MUSIC_U=') < 0) return;
  var old = $persistentStore.read('netease_cookie') || '';
  if (old === ck) return;
  $persistentStore.write(ck, 'netease_cookie');
  $persistentStore.write('v4 ' + new Date().toISOString(), 'netease_cookie_ver');
  console.log('[netease-cookie] 已更新 Cookie，长度 ' + ck.length);
  try {
    if (typeof $notification !== 'undefined' && $notification.post) {
      $notification.post('网易云音乐 Cookie 捕获', '已更新登录 Cookie', '长度 ' + ck.length + '，每日打卡可直接用');
    }
  } catch (e) {}
})();
$done({});
