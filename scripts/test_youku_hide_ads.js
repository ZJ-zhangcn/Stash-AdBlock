const assert = require("assert");
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const src = fs.readFileSync(path.join(__dirname, "Youku.hide-ads.js"), "utf8");

// Stash 运行时假实现：$environment 让脚本走 Stash 分支，$persistentStore 内存版。
function run({ url, request, response, store = {}, argument }) {
  const calls = [];
  const sandbox = {
    console: { log() {}, error() {} },
    $environment: { "stash-version": "5.2.0" },
    $script: { startTime: Date.now() },
    $persistentStore: {
      read: (k) => (k in store ? store[k] : null),
      write: (v, k) => ((store[k] = v), true),
    },
    $done: (r) => calls.push(r || {}),
    $request: request || { url },
  };
  if (response) sandbox.$response = { body: response };
  if (argument !== undefined) sandbox.$argument = argument;
  vm.runInNewContext(src, sandbox);
  assert.strictEqual(calls.length, 1, `$done 调用 ${calls.length} 次: ${url}`);
  return calls[0];
}

// 1. 开关面板：请求阶段返回 HTML
let out = run({ url: "https://activity.youku.com/youku-clean-settings" });
assert.strictEqual(out.response.status, 200);
assert.ok(out.response.body.includes("<title>Youku</title>"));

// 2. yk-ssp 广告接口：请求阶段直接给空响应
out = run({ url: "https://yk-ssp.ad.youku.com/uts/v1/video?x=1" });
assert.deepStrictEqual(JSON.parse(out.response.body), { attr: 0, seats: [], reqid: "0" });
out = run({ url: "https://yk-ssp.ad.youku.com/device/videoPageAd" });
assert.deepStrictEqual(JSON.parse(out.response.body), { VID: 0, ITEM: [] });
out = run({ url: "https://yk-ssp.ad.youku.com/dot/video?x=1" });
assert.deepStrictEqual(JSON.parse(out.response.body), { VID: 0, ITEM: [] });

// 3. 弹窗接口：请求阶段给成功空 data
out = run({ url: "https://un-acs.youku.com/gw/mtop.youku.xspace.poplayer.position.query/1.0/?a=1" });
assert.strictEqual(JSON.parse(out.response.body).ret[0].slice(0, 7), "SUCCESS");

// 3b. 上游 4 个空壳端点（2026-12-26 并入）
out = run({ url: "https://un-acs.youku.com/gw/mtop.youku.xmop.strategyfacadeservice.getcontent/1.0/?a=1" });
assert.deepStrictEqual(JSON.parse(out.response.body).data, { activityContents: [], contents: [] });
out = run({ url: "https://un-acs.youku.com/gw/mtop.youku.vip.onepay.smart.event.get/1.0/" });
assert.deepStrictEqual(JSON.parse(out.response.body).data, { result: "{}" });
out = run({ url: "https://un-acs.youku.com/gw/mtop.youku.vip.onepay.smart.rule.check/1.0/" });
assert.deepStrictEqual(JSON.parse(out.response.body).data, { configs: {} });
out = run({ url: "https://un-acs.youku.com/gw/mtop.youku.xspace.intelligence.gettotalconfig/1.0/" });
assert.deepStrictEqual(JSON.parse(out.response.body).data, {});

// 4. 不相关 URL 原样放行
out = run({ url: "https://example.com/x" });
assert.strictEqual(JSON.stringify(out), "{}");

// 5. 播放页 appinfo：删 ad / ykad，其余字段保留
out = run({
  url: "https://un-acs.youku.com/gw/mtop.youku.play.ups.appinfo.get/1.0/?a=1",
  response: JSON.stringify({ api: "mtop", data: { data: { ad: { a: 1 }, ykad: 1, keep: 2 } } }),
});
let body = JSON.parse(out.body);
assert.strictEqual(body.data.data.ad, undefined);
assert.strictEqual(body.data.data.ykad, undefined);
assert.strictEqual(body.data.data.keep, 2);

// 6. relationrecommend：App 11.2.31 是驼峰 WirelessRecommend，也要命中并清空搜索预设结果
out = run({
  url: "https://un-acs.youku.com/gw/mtop.relationrecommend.WirelessRecommend.recommend/1.0/",
  response: JSON.stringify({ data: { result: [{ extData: { search_id: "x" } }, { extData: { keep: 1 } }] } }),
});
assert.deepStrictEqual(JSON.parse(out.body).data.result, []);

// 7. 不匹配改写条件的响应：不改 body
out = run({
  url: "https://un-acs.youku.com/gw/mtop.youku.columbus.home.query/1.0/",
  response: JSON.stringify({ data: { keep: 1 } }),
});
assert.strictEqual(JSON.stringify(out), "{}");

// 8. 46 项开关：底栏开关走 $argument（Stash 传 JSON 字符串，Loon 传对象）
const lantern = JSON.stringify({
  data: { model: { configInfo: { bottomNavigate: { data: {
    bottomTabList: [{ typeName: "短剧" }, { typeName: "首页" }, { typeName: "我的" }],
  } } } } },
});
const lanternUrl = "https://un-acs.youku.com/gw/mtop.youku.haidai.lantern.appconfig.get/1.0/";
const tabs = (arg) => {
  const r = run({ url: lanternUrl, response: lantern, argument: arg });
  return JSON.parse(r.body).data.model.configInfo.bottomNavigate.data.bottomTabList.map((t) => t.typeName);
};
assert.deepStrictEqual(tabs(undefined), ["首页", "我的"]);
assert.deepStrictEqual(tabs({ tabShortDrama: false }), ["短剧", "首页", "我的"]);
assert.deepStrictEqual(tabs('{"tabShortDrama":false}'), ["短剧", "首页", "我的"]);

console.log("Youku.hide-ads ok");
