/*
 * 美团小程序每日签到（Loon cron 脚本）
 * 流程：getUserTaskByScene 查任务 → 找到「签到」且 CAN_RECEIVE → receiveAndOpUserTask。
 * 凭据放在 $persistentStore 的 mt_checkin（由「美团 签到凭据捕获」插件写入），仓库里不存 token。
 */
var BASE = 'https://cube.meituan.com/topcube/api/toc/taskCenter/';
var UA_DEFAULT = 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_7 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148  MicroMessenger/6.5.7 miniprogram MMP/1.17.1.107.2 MSC/1.107.2 group/12.71.402';

function notify(title, body) {
  try { if (typeof $notification !== 'undefined' && $notification.post) $notification.post(title, body || '', ''); } catch (e) {}
}

function readCfg() {
  try { return JSON.parse($persistentStore.read('mt_checkin') || '') || null; } catch (e) { return null; }
}

function post(path, body, cfg) {
  var q = 'k=member_1&csecpkgname=com.meituan.imeituan&csecplatform=2&csecversion=1.2.0&csecversionname=' + (cfg.appVersion || '12.71.402');
  var headers = {
    'content-type': 'application/json',
    'yodaversion': '1.14.118.6',
    'yodaready': 'native',
    'csecuuid': cfg.uuid,
    'csecuserid': String(cfg.userId),
    'token': cfg.token,
    'user-agent': cfg.userAgent || UA_DEFAULT,
    'referer': 'https://mmp.meituan.com/MSCSDK/0/service'
  };
  return new Promise(function (resolve, reject) {
    $httpClient.post({ url: BASE + path + '?' + q, headers: headers, body: JSON.stringify(body) }, function (err, resp, data) {
      if (err) return reject(new Error(String(err)));
      try { resolve(JSON.parse(data)); } catch (e) { reject(new Error('non-JSON: ' + String(data).slice(0, 160))); }
    });
  });
}

(async function () {
  var cfg = readCfg();
  if (!cfg || !cfg.token || !cfg.uuid || !cfg.userId) {
    var msg = '没有美团凭据：启用「美团 签到凭据捕获」插件后打开一次美团签到';
    console.log('[meituan-checkin] ' + msg);
    notify('美团签到', msg);
    return;
  }
  var base = {
    uuid: cfg.uuid, sourceActivityType: 3, ctype: 'mtiphone', userType: 'MT', appType: 1,
    userId: cfg.userId, lat: cfg.lat || 31.271864, lng: cfg.lng || 121.67054,
    sourceActivityId: 1, mini_program_token: cfg.token,
    appVersion: cfg.appVersion || '12.71.402', cityId: cfg.cityId || 10
  };
  var q = await post('getUserTaskByScene', base, cfg);
  if (q.code !== 0) {
    var m = '查询失败 code=' + q.code + ' ' + (q.msg || '');
    console.log('[meituan-checkin] ' + m);
    notify('美团签到异常', m);
    return;
  }
  var tasks = (q.data && q.data.tasks) || [];
  var sign = null;
  for (var i = 0; i < tasks.length; i++) if ((tasks[i].title || '').indexOf('签到') >= 0) { sign = tasks[i]; break; }
  if (!sign) { notify('美团签到异常', '没找到签到任务'); return; }
  var p = sign.taskProgress || {};
  var head = sign.title + ' ' + (p.reachedCount || 0) + '/' + (p.allCount || 0);
  // taskStatus 签过一次后会一直是 RECEIVED，不能拿它判断今天签没签；
  // 看子任务里最近一次 reachTime 是不是今天（东八区）。
  function dayOf(ts) { return new Date(ts + 8 * 3600000).toISOString().slice(0, 10); }
  var lastReach = 0;
  (sign.subTasks || []).forEach(function (st) { if (st.reachTime && st.reachTime > lastReach) lastReach = st.reachTime; });
  if (lastReach && dayOf(lastReach) === dayOf(Date.now())) {
    console.log('[meituan-checkin] 今日已签 ' + head);
    notify('美团签到', '今日已签 ' + head);
    return;
  }
  var body = Object.assign({}, base, {
    eventType: 1, taskNo: sign.taskNo, taskKey: sign.taskKey,
    needReachTask: false, needReportEvent: true, needReceiveTask: true
  });
  if (cfg.riskForm) body.riskForm = cfg.riskForm;
  var r = await post('receiveAndOpUserTask', body, cfg);
  if (r.code !== 0) {
    var f = '签到失败 code=' + r.code + ' ' + (r.msg || '');
    console.log('[meituan-checkin] ' + f + ' ' + head);
    notify('美团签到失败', f + '｜' + head);
    return;
  }
  var d = r.data || {};
  var dp = d.taskProgress || {};
  var ok = '签到成功 ' + head + ' → ' + (dp.reachedCount || 0) + '/' + (dp.allCount || 0);
  console.log('[meituan-checkin] ' + ok);
  notify('美团签到成功', ok);
})().catch(function (e) {
  var m = '脚本异常：' + (e && e.message ? e.message : e);
  console.log('[meituan-checkin] ' + m);
  notify('美团签到异常', m);
}).then(function () {
  try { $done({}); } catch (e) {}
});
