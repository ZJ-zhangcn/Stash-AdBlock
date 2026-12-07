// node scripts/test_cmb_getmarketconfig.js —— 回放真实响应形状，确认只动 MarketingPage。
const assert = require("assert");
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const src = fs.readFileSync(path.join(__dirname, "cmb-getmarketconfig.js"), "utf8");

function run(body) {
  let out;
  vm.runInNewContext(src, { $response: { body }, $done: (r) => { out = r; } });
  return out;
}

const cfg = {
  MarketingPage: { Enable: true, ImageInfo: [{ id: "kaiping_1" }] },
  FloatWindow: { Enable: true },
  FestivalCommon: { title: "x" },
  AppInnerCfg: { y: 2 },
  RcmCommonLog: { MarketingPage: [{ a: 1 }] },
};

// 1. 普通 JSON：只清 MarketingPage，其他运营位逐字段不变
let out = run(JSON.stringify(cfg));
let obj = JSON.parse(out.body);
assert.strictEqual(obj.MarketingPage.Enable, false);
assert.deepStrictEqual(obj.MarketingPage.ImageInfo, []);
assert.deepStrictEqual(obj.FloatWindow, cfg.FloatWindow);
assert.deepStrictEqual(obj.FestivalCommon, cfg.FestivalCommon);
assert.deepStrictEqual(obj.AppInnerCfg, cfg.AppInnerCfg);
assert.deepStrictEqual(obj.RcmCommonLog.MarketingPage, []);

// 2. URL 编码 JSON：解码处理，返回体仍是编码形态
out = run(encodeURIComponent(JSON.stringify(cfg)));
assert.ok(out.body.indexOf("%22") !== -1, "should stay url-encoded");
obj = JSON.parse(decodeURIComponent(out.body));
assert.strictEqual(obj.MarketingPage.Enable, false);
assert.deepStrictEqual(obj.FestivalCommon, cfg.FestivalCommon);

// 3. 没有 MarketingPage：原样返回（vm 上下文里的对象原型不同，按序列化比较）
assert.strictEqual(JSON.stringify(run(JSON.stringify({ FloatWindow: { Enable: true } }))), "{}");

// 4. 非 JSON：原样返回
assert.strictEqual(JSON.stringify(run("error=1&msg=bad")), "{}");

console.log("cmb-getmarketconfig ok");
