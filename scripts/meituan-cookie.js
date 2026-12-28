/*
 * 美团小程序签到凭据捕获（Loon http-request，挂在 cube.meituan.com/topcube/api/toc/taskCenter/）
 * 抓请求头里的 token / csecuuid / csecuserid 与请求体里的 riskForm / 经纬度 / taskKey，存到 $persistentStore 的 mt_checkin。
 * token 或 riskForm 变了才通知（10 分钟最多一条）；没变只更新字段，不打扰。
 */
(function () {
  var h = $request.headers || {};
  function get(name) {
    for (var k in h) if (k.toLowerCase() === name) return h[k];
    return '';
  }
  var token = get('token');
  if (!token) return;
  var cfg = {};
  try { cfg = JSON.parse($persistentStore.read('mt_checkin') || '') || {}; } catch (e) { cfg = {}; }
  var oldToken = cfg.token || '';
  var oldRisk = cfg.riskForm || '';
  cfg.token = token;
  var uuid = get('csecuuid'); if (uuid) cfg.uuid = uuid;
  var uid = get('csecuserid'); if (uid) cfg.userId = Number(uid);
  var m = ($request.url || '').match(/csecversionname=([^&]+)/);
  if (m) cfg.appVersion = m[1];
  var ua = get('user-agent'); if (ua) cfg.userAgent = ua;
  var newRisk = '';
  try {
    var b = JSON.parse($request.body || '{}');
    if (b.riskForm) { newRisk = b.riskForm; cfg.riskForm = newRisk; }
    if (b.lat) cfg.lat = b.lat;
    if (b.lng) cfg.lng = b.lng;
    if (b.cityId) cfg.cityId = b.cityId;
    if (b.taskKey) cfg.taskKey = b.taskKey;
  } catch (e) {}
  $persistentStore.write(JSON.stringify(cfg), 'mt_checkin');
  // 调试：把签到/上报两个接口的原始请求体存下来，方便和脚本自己拼的 body 对比
  var u = $request.url || '';
  if (/receiveAndOpUserTask|reportUserEvent/.test(u)) {
    try {
      $persistentStore.write(JSON.stringify({ url: u, headers: { token: (token || '').length, csecuuid: get('csecuuid'), csecuserid: get('csecuserid') }, body: $request.body || '' }), /receiveAndOpUserTask/.test(u) ? 'mt_last_receive' : 'mt_last_report');
    } catch (e) {}
  }
  console.log('[meituan-cookie] 已更新凭据 token=' + token.length + ' riskForm=' + (cfg.riskForm ? cfg.riskForm.length : 0));

  var tokenChanged = oldToken !== token;
  var riskChanged = !!newRisk && newRisk !== oldRisk;
  if (!tokenChanged && !riskChanged) return;
  var now = Date.now();
  if (now - Number($persistentStore.read('mt_checkin_notify_at') || 0) < 600000) return;
  $persistentStore.write(String(now), 'mt_checkin_notify_at');
  try {
    if (typeof $notification !== 'undefined' && $notification.post) {
      var what = (tokenChanged ? 'token' : '') + (tokenChanged && riskChanged ? ' + ' : '') + (riskChanged ? 'riskForm' : '');
      $notification.post('美团签到凭据', '已捕获 ' + what, '每日签到脚本可直接用');
    }
  } catch (e) {}
})();
$done({});
