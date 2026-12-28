/*
 * 美团小程序签到凭据捕获（Loon http-request，挂在 cube.meituan.com/topcube/api/toc/taskCenter/）
 * 抓请求头里的 token / csecuuid / csecuserid 与请求体里的 riskForm / 经纬度 / taskKey，存到 $persistentStore 的 mt_checkin。
 * token 或 riskForm 变了才通知（10 分钟最多一条）；没变只更新字段，不打扰。
 */

function shanghaiDay(ts) { return new Date(ts + 8 * 3600000).toISOString().slice(0, 10); }

function autoSign(cfg) {
  var today = shanghaiDay(Date.now());
  if ($persistentStore.read('mt_sign_day') === today) { console.log('[meituan-cookie] 今日已自动签过，跳过'); return; }
  var BASE = 'https://cube.meituan.com/topcube/api/toc/taskCenter/';
  var q = 'k=member_1&csecpkgname=com.meituan.imeituan&csecplatform=2&csecversion=1.2.0&csecversionname=' + (cfg.appVersion || '12.71.402');
  var headers = {
    'content-type': 'application/json', 'yodaversion': '1.14.118.6', 'yodaready': 'native',
    'csecuuid': cfg.uuid, 'csecuserid': String(cfg.userId), 'token': cfg.token,
    'user-agent': cfg.userAgent || '', 'referer': 'https://mmp.meituan.com/MSCSDK/0/service'
  };
  var base = {
    uuid: cfg.uuid, sourceActivityType: 3, ctype: 'mtiphone', userType: 'MT', appType: 1,
    userId: cfg.userId, lat: cfg.lat || 31.271864, lng: cfg.lng || 121.67054,
    sourceActivityId: 1, mini_program_token: cfg.token,
    appVersion: cfg.appVersion || '12.71.402', cityId: cfg.cityId || 10
  };
  function post(path, body) {
    return new Promise(function (resolve, reject) {
      $httpClient.post({ url: BASE + path + '?' + q, headers: headers, body: JSON.stringify(body) }, function (err, resp, data) {
        if (err) return reject(new Error(String(err)));
        try { resolve(JSON.parse(data)); } catch (e) { reject(new Error('non-JSON: ' + String(data).slice(0, 120))); }
      });
    });
  }
  function notify(title, body) {
    try { if (typeof $notification !== 'undefined' && $notification.post) $notification.post(title, body || '', ''); } catch (e) {}
  }
  post('getUserTaskByScene', base).then(function (res) {
    if (res.code !== 0) { console.log('[meituan-cookie] 查询失败 ' + JSON.stringify(res).slice(0, 120)); return; }
    var tasks = (res.data && res.data.tasks) || [];
    var sign = null;
    for (var i = 0; i < tasks.length; i++) if ((tasks[i].title || '').indexOf('签到') >= 0) { sign = tasks[i]; break; }
    if (!sign) { console.log('[meituan-cookie] 没找到签到任务'); return; }
    var lastReach = 0;
    (sign.subTasks || []).forEach(function (st) { if (st.reachTime && st.reachTime > lastReach) lastReach = st.reachTime; });
    if (lastReach && shanghaiDay(lastReach) === today) { console.log('[meituan-cookie] 今日已签'); return; }
    var body = Object.assign({}, base, {
      eventType: 1, taskNo: sign.taskNo, taskKey: sign.taskKey,
      needReachTask: false, needReportEvent: true, needReceiveTask: true, riskForm: cfg.riskForm
    });
    return post('receiveAndOpUserTask', body).then(function (r) {
      if (r.code !== 0) { console.log('[meituan-cookie] 自动签到失败 code=' + r.code + ' ' + (r.msg || '')); notify('美团签到失败', 'code=' + r.code + ' ' + (r.msg || '')); return; }
      var dp = (r.data && r.data.taskProgress) || {};
      $persistentStore.write(today, 'mt_sign_day');
      console.log('[meituan-cookie] 自动签到成功 ' + (dp.reachedCount || 0) + '/' + (dp.allCount || 0));
      notify('美团签到成功', '连续循环签到 ' + (dp.reachedCount || 0) + '/' + (dp.allCount || 0));
    });
  }).catch(function (e) { console.log('[meituan-cookie] autoSign fail ' + (e && e.message ? e.message : e)); });
}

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

  // 抓到新的 riskForm 就顺手自动签到（App 的 riskForm 是实时风控凭据，放久了会 code=4）
  if (newRisk && newRisk !== oldRisk) {
    try { autoSign(cfg); } catch (e) { console.log('[meituan-cookie] autoSign err ' + e); }
  }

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
