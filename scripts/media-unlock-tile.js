// Stash Tile：媒体解锁检测（B站港澳台 / YouTube Premium / ChatGPT Web+App / Gemini / Netflix / Disney+ / TikTok）
//
// 一个脚本按 $argument 分派：覆写里每块 tile 传自己的 name（bilibili / youtube / chatgpt-web / chatgpt-ios / gemini / netflix / disney / tiktok）。
// 端点与判据参考 qsoyq/stash 的 media-unlock-checker；Netflix 用社区通用的两片法。
// 相对原版：ChatGPT 拆成 Web / App 两块（各自带地区）；Gemini 只留 v2 一套逻辑；
// 删掉推送、持久化、cookie、DOMParser 这些没人调用的死代码。

const TIMEOUT = 15;

function request(method, url, options) {
  return new Promise((resolve) => {
    $httpClient[method](Object.assign({ url, timeout: TIMEOUT }, options || {}), (error, response, data) => {
      resolve({
        error: error || null,
        status: (response && (response.status || response.statusCode)) || 0,
        headers: (response && response.headers) || {},
        data: typeof data === 'string' ? data : '',
      });
    });
  });
}

const httpGet = (url, options) => request('get', url, options);
const httpPost = (url, options) => request('post', url, options);

// 三位国家码只认表里的：不能直接取前两位（CHN 前两位 CH 会变瑞士旗），不认识的不显示国旗
const ALPHA3 = {
  USA: 'US', CAN: 'CA', GBR: 'GB', FRA: 'FR', DEU: 'DE', KOR: 'KR', CHN: 'CN', HKG: 'HK',
  TWN: 'TW', MAC: 'MO', JPN: 'JP', SGP: 'SG', MYS: 'MY', THA: 'TH', VNM: 'VN', PHL: 'PH',
  IDN: 'ID', IND: 'IN', AUS: 'AU', NZL: 'NZ', RUS: 'RU', UKR: 'UA', TUR: 'TR', ARE: 'AE',
  ISR: 'IL', NLD: 'NL', CHE: 'CH', AUT: 'AT', IRL: 'IE', ESP: 'ES', PRT: 'PT', ITA: 'IT',
  POL: 'PL', SWE: 'SE', NOR: 'NO', DNK: 'DK', FIN: 'FI', BRA: 'BR', ARG: 'AR', MEX: 'MX',
  CHL: 'CL', ZAF: 'ZA', IRN: 'IR', PRK: 'KP', CUB: 'CU', SYR: 'SY', BLR: 'BY',
};

function flag(code) {
  let c = String(code || '').toUpperCase();
  if (c.length === 3) c = ALPHA3[c] || '';
  if (c.length !== 2) return '';
  return String.fromCodePoint(...[...c].map((ch) => 127397 + ch.charCodeAt(0)));
}

function regionLabel(code) {
  return `${flag(code)}${String(code || '').toUpperCase()}`;
}

// ---- 哔哩哔哩港澳台：code 0 可播，-10403 地区限制 ----
function bilibiliVerdict(body) {
  if (!body) return 'Failed';
  if (body.code === 0) return 'Yes';
  if (body.code === -10403) return 'No';
  return 'Failed';
}

async function checkBilibili() {
  const res = await httpGet('https://api.bilibili.com/pgc/player/web/playurl?avid=18281381&cid=29892777&qn=0&type=&otype=json&ep_id=183799&fourk=1&fnver=0&fnval=16&module=bangumi');
  if (res.error) return 'Failed';
  let body = null;
  try { body = JSON.parse(res.data); } catch (e) { /* 落到 Failed */ }
  return bilibiliVerdict(body);
}

// ---- YouTube Premium ----
function youtubeVerdict(html) {
  if (!html) return 'Failed';
  if (html.includes('Premium is not available in your country') || html.includes('Premium is not available in your region')) return 'No';
  if (!html.includes('ad-free')) return 'Failed';
  const m = html.match(/"GL":\s*"([A-Z]{2})"/);
  return m ? `Yes, Region: ${regionLabel(m[1])}` : 'Yes';
}

async function checkYoutube() {
  // hl=en 必带：非英语地区默认返回本地化页面，判据英文串会全部落空（2026-12-15 JP 实测）
  const res = await httpGet('https://www.youtube.com/premium?hl=en');
  if (res.error) return 'Failed';
  return youtubeVerdict(res.data);
}

// ---- ChatGPT：拆成 Web / App(iOS) 两块磁贴，各自带地区（chat.openai.com/cdn-cgi/trace 的 loc=）----
function chatgptRegion(trace) {
  const m = trace.match(/^loc=([A-Z]{2})$/m);
  return m ? regionLabel(m[1]) : 'Unknown';
}

function chatgptWebVerdict(data) {
  if (!data) return 'Failed';
  return data.includes('unsupported_country') ? 'Unsupported' : 'Yes';
}

function chatgptIosVerdict(data) {
  if (!data) return 'Failed';
  if (data.includes('You may be connected to a disallowed ISP')) return 'ISP Blocked';
  if (data.includes('Request is not allowed. Please try again later.')) return 'Yes';
  if (data.includes('Sorry, you have been blocked')) return 'Blocked';
  return 'Failed';
}

// 磁贴只有一行（2026-12-15 真机），失败原因压短：'Yes, Region: xx' / '<原因> · xx'
function chatgptTile(verdict, region) {
  if (verdict === 'Yes') return `Yes, Region: ${region}`;
  return `${verdict} · ${region}`;
}

async function chatgptCheck(url, verdictFn) {
  const [trace, res] = await Promise.all([
    httpGet('https://chat.openai.com/cdn-cgi/trace'),
    httpGet(url),
  ]);
  return chatgptTile(
    verdictFn(res.error ? '' : res.data),
    trace.error ? 'Unknown' : chatgptRegion(trace.data),
  );
}

function checkChatgptWeb() {
  return chatgptCheck('https://api.openai.com/compliance/cookie_requirements', chatgptWebVerdict);
}
function checkChatgptIos() {
  return chatgptCheck('https://ios.chat.openai.com/', chatgptIosVerdict);
}

// ---- Gemini：首页标记 → 读不到就 RPC 判可达 + 同分流站点地区推断 ----
// Gemini 不支持的地区（ISO 3166-1 alpha-3），仅在读不到首页解锁标记时用来推断
const GEMINI_UNSUPPORTED = ['CHN', 'RUS', 'BLR', 'IRN', 'PRK', 'CUB', 'SYR'];
// 同属 GEOSITE google-gemini 的站点：首页小，且带与 Gemini 同源的 OneGoogle 地区字段 ,2,1,200,"XXX"
const GEMINI_PROBE_HOSTS = ['jules.google.com', 'opal.google.com', 'flow.google.com'];

function parseGeminiHomepage(data) {
  const ok = /45631641(?:,null,true|\\?"\s*:\s*true)/.test(data);
  const m = data.match(/,2,1,200,"([A-Z]{3})"/);
  const result = ok ? 'Yes' : 'No';
  return m ? `${result}, Region: ${regionLabel(m[1])}` : result;
}

async function geminiReachable() {
  const rpcid = 'otAQ7b';
  const res = await httpPost(`https://gemini.google.com/_/BardChatUi/data/batchexecute?rpcids=${rpcid}`, {
    headers: { 'Content-Type': 'application/x-www-form-urlencoded;charset=UTF-8' },
    body: 'f.req=' + encodeURIComponent(JSON.stringify([[[rpcid, '[]', null, 'generic']]])),
  });
  return !res.error && res.data.includes(`"wrb.fr","${rpcid}"`);
}

async function geminiProbeRegion() {
  for (const host of GEMINI_PROBE_HOSTS) {
    const res = await httpGet(`https://${host}/`);
    const m = res.data.match(/,2,1,200,"([A-Z]{3})"/);
    if (m) return m[1];
  }
  return '';
}

async function checkGemini() {
  const res = await httpGet('https://gemini.google.com');
  if (!res.error && res.data) return parseGeminiHomepage(res.data);
  // 首页响应头约 26KB，Stash $httpClient 会直接报 client error → 走 RPC + 地区推断
  if (!(await geminiReachable())) return 'Failed';
  const code = await geminiProbeRegion();
  if (!code) return 'Unknown（无法获取地区）';
  const result = GEMINI_UNSUPPORTED.includes(code) ? 'No' : 'Yes';
  return `${result}, Region: ${regionLabel(code)}（按地区推断）`;
}

// ---- Netflix：两片法 ----
// 81280792 = 乐高幻影忍者（自制）；70143836 = 绝命毒师（非自制，地区版权）
// 两片都 404 → 仅自制剧；任一 200 → 全解锁；403 → 不可用
function netflixVerdict(s1, s2) {
  if (s1 === 404 && s2 === 404) return 'originals';
  if (s1 === 403 || s2 === 403) return 'no';
  if (s1 === 200 || s1 === 301 || s2 === 200 || s2 === 301) return 'full';
  return `Failed (${s1}/${s2})`;
}

function netflixRegion(html) {
  const m = String(html || '').match(/"requestCountry":\{[^}]*?"id":"([A-Z]{2})"/);
  return m ? m[1] : '';
}

async function checkNetflix() {
  const [original, licensed] = await Promise.all([
    httpGet('https://www.netflix.com/title/81280792'),
    httpGet('https://www.netflix.com/title/70143836'),
  ]);
  if (original.error || licensed.error) return 'Failed';
  const verdict = netflixVerdict(original.status, licensed.status);
  if (verdict === 'originals') return '仅自制剧';
  if (verdict === 'no') return 'No';
  if (verdict !== 'full') return verdict;
  const code = netflixRegion(original.data) || netflixRegion(licensed.data);
  return code ? `全解锁, Region: ${regionLabel(code)}` : '全解锁';
}

// ---- Disney+：devices → token → graphql 三步（社区通用流程）；地区与 inSupportedLocation 从 graphql 响应取 ----
const DISNEY_AUTH = 'Bearer ZGlzbmV5JmJyb3dzZXImMS4wLjA.Cu56AgSfBTDag5NiRA81oLHkDZfu5L3CKadnefEAY84';
const DISNEY_DEVICES = 'https://disney.api.edge.bamgrid.com/devices';
const DISNEY_TOKEN = 'https://disney.api.edge.bamgrid.com/token';
const DISNEY_GRAPHQL = 'https://disney.api.edge.bamgrid.com/graph/v1/device/graphql';

function disneyField(data, name) {
  const m = String(data).match(new RegExp(`"${name}"\\s*:\\s*"([^"]+)"`));
  return m ? m[1] : '';
}

function disneyVerdict(gqlData) {
  const region = disneyField(gqlData, 'countryCode').toUpperCase();
  if (!region) return 'Failed';
  if (!/"inSupportedLocation"\s*:\s*true/.test(gqlData)) return 'No（未上线）';
  return `Yes, Region: ${regionLabel(region)}`;
}

async function checkDisney() {
  const jsonHeaders = { authorization: DISNEY_AUTH, 'content-type': 'application/json' };
  // 1) device assertion
  const dev = await httpPost(DISNEY_DEVICES, {
    headers: jsonHeaders,
    body: '{"deviceFamily":"browser","applicationRuntime":"chrome","deviceProfile":"windows","attributes":{}}',
  });
  if (dev.error) return 'Failed';
  if (dev.status === 403) return 'No';
  const assertion = disneyField(dev.data, 'assertion');
  if (!assertion) return 'Failed';

  // 2) assertion → refresh_token
  const tok = await httpPost(DISNEY_TOKEN, {
    headers: { authorization: DISNEY_AUTH, 'content-type': 'application/x-www-form-urlencoded' },
    body: 'grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Atoken-exchange'
      + '&latitude=0&longitude=0&platform=browser'
      + `&subject_token=${encodeURIComponent(assertion)}`
      + '&subject_token_type=urn%3Abamtech%3Aparams%3Aoauth%3Atoken-type%3Adevice',
  });
  if (tok.error) return 'Failed';
  if (tok.status === 403 || tok.data.includes('forbidden-location')) return 'No';
  const refreshToken = disneyField(tok.data, 'refresh_token');
  if (!refreshToken) return 'Failed';

  // 3) refreshToken mutation → countryCode / inSupportedLocation
  const gql = await httpPost(DISNEY_GRAPHQL, {
    headers: jsonHeaders,
    body: JSON.stringify({
      query: 'mutation refreshToken($input: RefreshTokenInput!) { refreshToken(refreshToken: $input) { activeSession { sessionId } } }',
      variables: { input: { refreshToken } },
    }),
  });
  if (gql.error) return 'Failed';
  return disneyVerdict(gql.data);
}

// ---- TikTok：/explore 页面里的 "region":"XX"（只认两位大写，避开 mssdk 的 "ttp" / "US-TTP"）----
function tiktokVerdict(html) {
  if (!html) return 'Failed';
  const lower = html.toLowerCase();
  if (html.includes('tiktok.com/hk/notfound') || lower.includes('not available in your region')
    || lower.includes('tiktok is not available') || lower.includes('access denied')) return 'No';
  const m = html.match(/"region"\s*:\s*"([A-Z]{2})"/);
  return m ? `Yes, Region: ${regionLabel(m[1])}` : 'No';
}

async function checkTiktok() {
  const res = await httpGet('https://www.tiktok.com/explore');
  if (res.error) return 'Failed';
  return tiktokVerdict(res.data);
}

const CHECKS = {
  bilibili: checkBilibili,
  youtube: checkYoutube,
  'chatgpt-web': checkChatgptWeb,
  'chatgpt-ios': checkChatgptIos,
  gemini: checkGemini,
  netflix: checkNetflix,
  disney: checkDisney,
  tiktok: checkTiktok,
};

// ---- 并发：Stash 是逐块磁贴调脚本的（8 块 = 8 次脚本运行，串行），单次脚本内只能控制自己的请求。
// 做法：先跑的那块用 Promise.all 并发跑完全部 8 项，结果快照写 $persistentStore（按出口 IP 存，
// 长按不同节点检测互不串），后面的磁贴只做一次 trace 拿 IP + 读快照 —— 总等待≈最慢的一项。
// 万一是真并发起跑：先到者写 claim，15s 内后到者只跑自己那一项（不重复跑 8 项）。
const SNAPSHOT_KEY = 'media-unlock-tile-snapshot';
const SNAPSHOT_TTL = 15 * 60 * 1000;
const CLAIM_TTL = 15000;

function readSnapshots() {
  try { return JSON.parse($persistentStore.read(SNAPSHOT_KEY) || '{}') || {}; } catch (e) { return {}; }
}

function writeSnapshots(snap) {
  try { $persistentStore.write(JSON.stringify(snap), SNAPSHOT_KEY); } catch (e) { /* 没有持久化就退回逐块跑 */ }
}

function egressIp(trace) {
  const m = String(trace || '').match(/^ip=(.+)$/m);
  return m ? m[1].trim() : '';
}

async function checkAll(checks) {
  const names = Object.keys(checks);
  const results = await Promise.all(names.map((n) => checks[n]()));
  const out = {};
  names.forEach((n, i) => { out[n] = results[i]; });
  return out;
}

async function runCheck(name, checks) {
  const own = checks[name];
  if (!own) return '未知检测项';

  let ip = '';
  const tr = await httpGet('https://chat.openai.com/cdn-cgi/trace', { timeout: 6 });
  if (!tr.error) ip = egressIp(tr.data);

  const now = Date.now();
  let snap = ip ? readSnapshots() : {};
  const hit = ip ? snap[ip] : null;
  if (hit && hit.results && now - hit.ts < SNAPSHOT_TTL) return hit.results[name] || own();

  if (ip && !(hit && hit.claim && now - hit.claim < CLAIM_TTL)) {
    snap = readSnapshots();
    snap[ip] = { claim: now };
    writeSnapshots(snap);
    const results = await checkAll(checks);
    snap = readSnapshots();
    const cutoff = Date.now() - 24 * 60 * 60 * 1000;
    for (const k of Object.keys(snap)) if ((snap[k].ts || snap[k].claim || 0) < cutoff) delete snap[k];
    snap[ip] = { ts: Date.now(), results };
    writeSnapshots(snap);
    return results[name];
  }
  return own();
}

// ===== Stash 运行时入口（$argument / $done）=====
(async () => {
  const name = typeof $argument === 'string' ? $argument.trim() : '';
  try {
    $done({ content: await runCheck(name, CHECKS) });
  } catch (e) {
    console.log(`[media-unlock] ${e && e.message ? e.message : e}`);
    $done({ content: 'Failed' });
  }
})();
