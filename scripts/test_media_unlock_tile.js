// 纯逻辑自检：判定分支 + 地区解析。不发请求（在 Stash 里数据由 $httpClient 喂进来）。
// 跑法：node scripts/test_media_unlock_tile.js
const assert = require('assert');
const fs = require('fs');
const path = require('path');

const src = fs.readFileSync(path.join(__dirname, 'media-unlock-tile.js'), 'utf8');
const pure = src.split('// ===== Stash 运行时入口')[0];
const api = new Function(
  pure +
  '\nreturn { flag, regionLabel, bilibiliVerdict, youtubeVerdict, chatgptRegion, chatgptWebVerdict, chatgptIosVerdict, chatgptTile, parseGeminiHomepage, netflixVerdict, netflixRegion, disneyField, disneyVerdict, tiktokVerdict, egressIp, runCheck };'
)();

// 国家码 → 国旗（未收录的三位码不能截前两位：CHN → CH 会变瑞士旗）
assert.strictEqual(api.flag('US'), '🇺🇸');
assert.strictEqual(api.flag('jp'), '🇯🇵');
assert.strictEqual(api.flag('USA'), '🇺🇸');
assert.strictEqual(api.flag('CHN'), '🇨🇳');
assert.strictEqual(api.flag('XYZ'), '', '未收录三位码应返回空');
assert.strictEqual(api.regionLabel('JPN'), '🇯🇵JPN');

// B站港澳台：0 可播 / -10403 地区限制 / 其他 Failed
assert.strictEqual(api.bilibiliVerdict({ code: 0 }), 'Yes');
assert.strictEqual(api.bilibiliVerdict({ code: -10403 }), 'No');
assert.strictEqual(api.bilibiliVerdict({ code: 1 }), 'Failed');
assert.strictEqual(api.bilibiliVerdict(null), 'Failed');

// YouTube Premium
assert.strictEqual(api.youtubeVerdict('x YouTube Premium is not available in your country y'), 'No');
assert.strictEqual(api.youtubeVerdict('enjoy ad-free access ... "GL":"JP" ...'), 'Yes, Region: 🇯🇵JP');
assert.strictEqual(api.youtubeVerdict('nothing here'), 'Failed');

// ChatGPT：trace 地区 / Web / iOS
assert.strictEqual(api.chatgptRegion('ip=1.2.3.4\nloc=US\n'), '🇺🇸US');
assert.strictEqual(api.chatgptRegion('garbage'), 'Unknown');
assert.strictEqual(api.chatgptWebVerdict('{"cookie_consent_required": false}'), 'Yes');
assert.strictEqual(api.chatgptWebVerdict('{"unsupported_country": "CN"}'), 'Unsupported');
assert.strictEqual(api.chatgptWebVerdict(''), 'Failed');
assert.strictEqual(api.chatgptIosVerdict('{"cf_details":"Request is not allowed. Please try again later."}'), 'Yes');
assert.strictEqual(api.chatgptIosVerdict('You may be connected to a disallowed ISP.'), 'ISP Blocked');
assert.strictEqual(api.chatgptIosVerdict('Sorry, you have been blocked'), 'Blocked');
assert.strictEqual(api.chatgptIosVerdict(''), 'Failed');
// 每块磁贴自己一行：Yes 带 Region，失败带短原因 + 地区
assert.strictEqual(api.chatgptTile('Yes', '🇺🇸US'), 'Yes, Region: 🇺🇸US');
assert.strictEqual(api.chatgptTile('Unsupported', '🇨🇳CN'), 'Unsupported · 🇨🇳CN');
assert.strictEqual(api.chatgptTile('Failed', 'Unknown'), 'Failed · Unknown');
assert.strictEqual(api.chatgptTile('Blocked', '🇭🇰HK'), 'Blocked · 🇭🇰HK');

// Gemini 首页：旧格式 45631641,null,true / 新格式 "45631641":true；地区 UTF 3 位码
assert.strictEqual(api.parseGeminiHomepage('abc 45631641,null,true ,2,1,200,"USA" xyz'), 'Yes, Region: 🇺🇸USA');
assert.strictEqual(api.parseGeminiHomepage('abc 45631641,null,false ,2,1,200,"CHN" xyz'), 'No, Region: 🇨🇳CHN');
assert.strictEqual(api.parseGeminiHomepage('abc \\"45631641\\":true ,2,1,200,"SGP" xyz'), 'Yes, Region: 🇸🇬SGP');
assert.strictEqual(api.parseGeminiHomepage('nothing'), 'No');

// Netflix 两片法：双 404 仅自制 / 双 403 不可用 / 任一 200 全解锁 / 其他 Failed
assert.strictEqual(api.netflixVerdict(200, 200), 'full');
assert.strictEqual(api.netflixVerdict(200, 404), 'full');
assert.strictEqual(api.netflixVerdict(404, 404), 'originals');
assert.strictEqual(api.netflixVerdict(403, 403), 'no');
assert.strictEqual(api.netflixVerdict(500, 500), 'Failed (500/500)');
const nfHtml = '"requestCountry":{"supportedLocales":["en"],"id":"JP","countryName":"Japan","defaultLocale":"ja"}';
assert.strictEqual(api.netflixRegion(nfHtml), 'JP');
assert.strictEqual(api.netflixRegion('nothing'), '');

// Disney+：字段提取 + graphql 判定（片段取自 2026-12-15 US 实测响应）
assert.strictEqual(api.disneyField('{"assertion":"abc.def"}', 'assertion'), 'abc.def');
const disneyGql = '{"extensions":{"sdk":{"session":{"inSupportedLocation":true,"location":{"countryCode":"US","asn":2914}}}}}';
assert.strictEqual(api.disneyVerdict(disneyGql), 'Yes, Region: 🇺🇸US');
assert.strictEqual(api.disneyVerdict('{"inSupportedLocation":false,"location":{"countryCode":"CN"}}'), 'No（未上线）');
assert.strictEqual(api.disneyVerdict('{"foo":1}'), 'Failed');

// TikTok：region 只认两位大写（避开 mssdk 的 "ttp" / "US-TTP"），notfound → No
assert.strictEqual(api.tiktokVerdict('{"region":"ttp"} x {"region":"US-TTP"} y {"region":"US"}'), 'Yes, Region: 🇺🇸US');
assert.strictEqual(api.tiktokVerdict('go https://www.tiktok.com/hk/notfound'), 'No');
assert.strictEqual(api.tiktokVerdict('TikTok is not available in your region'), 'No');
assert.strictEqual(api.tiktokVerdict(''), 'Failed');

// 并发快照：第一块磁贴跑全套写快照，后面的只发 1 次 trace 读快照；换出口 IP（换节点）不串快照
assert.strictEqual(api.egressIp('ip=1.2.3.4\nloc=US\n'), '1.2.3.4');
assert.strictEqual(api.egressIp('loc=US'), '');

(async () => {
  let calls = 0;
  let checkRuns = 0;
  let traceIp = '1.2.3.4';
  const store = {};
  globalThis.$persistentStore = { read: (k) => store[k], write: (v, k) => { store[k] = v; return true; } };
  globalThis.$httpClient = { get(opts, cb) { calls++; setTimeout(() => cb(null, { status: 200 }, `ip=${traceIp}\nloc=US\n`), 0); } };
  const fake = {
    a: async () => { checkRuns++; return 'A'; },
    b: async () => { checkRuns++; return 'B'; },
  };

  assert.strictEqual(await api.runCheck('a', fake), 'A');
  assert.strictEqual(calls, 1, '块 1 只发 1 次 trace');
  assert.strictEqual(checkRuns, 2, '块 1 并发跑完全部检测项');
  assert.strictEqual(await api.runCheck('b', fake), 'B');
  assert.strictEqual(calls, 2, '块 2 只多发 1 次 trace');
  assert.strictEqual(checkRuns, 2, '块 2 读快照，不重跑');
  traceIp = '5.6.7.8';
  assert.strictEqual(await api.runCheck('a', fake), 'A');
  assert.strictEqual(calls, 3);
  assert.strictEqual(checkRuns, 4, '换节点（IP 变）重新跑全套');

  delete globalThis.$persistentStore;
  delete globalThis.$httpClient;
  console.log('media-unlock-tile ok');
})();
