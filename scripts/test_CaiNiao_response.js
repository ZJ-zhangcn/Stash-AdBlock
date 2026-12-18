const assert = require("assert");
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const src = fs.readFileSync(path.join(__dirname, "CaiNiao-response.js"), "utf8");
function run(url, value) {
  let out;
  vm.runInNewContext(src, {
    $request: { url },
    $response: { body: JSON.stringify(value) },
    $done: (result) => { out = result; },
  });
  return out;
}

let input = { data: { data: { data: { mainSearch: { bizData: { searchContents: [1] } }, operationList: [2], keep: 3 } } } };
let out = run("https://e2e-mtop.cainiao.com/gw/mtop.cainiao.app.e2e.engine.page.fetch", input);
let obj = JSON.parse(out.body);
assert.strictEqual(obj.data.data.data.mainSearch.bizData.searchContents, undefined);
assert.strictEqual(obj.data.data.data.operationList, undefined);
assert.strictEqual(obj.data.data.data.keep, 3);

input = { data: { data: { banner: [1], activity: [2], vip: [3], keep: 4 } } };
out = run("https://e2e-mtop.cainiao.com/gw/mtop.cainiao.app.e2e.engine.page.fetch.cn", input);
obj = JSON.parse(out.body);
assert.strictEqual(obj.data.data.banner, undefined);
assert.strictEqual(obj.data.data.activity, undefined);
assert.strictEqual(obj.data.data.vip, undefined);
assert.strictEqual(obj.data.data.keep, 4);

input = { data: { result: { placeContentMap: { "780001": { contentList: [1] }, "other": { contentList: [2] } } } } };
out = run("https://longquan-mtop.cainiao.com/gw/mtop.com.cainiao.longquan.place.getpageresourcecontent.cn", input);
obj = JSON.parse(out.body);
assert.strictEqual(obj.data.result.placeContentMap["780001"].contentList, undefined);
assert.deepStrictEqual(JSON.parse(JSON.stringify(obj.data.result.placeContentMap.other.contentList)), [2]);

out = run("https://netflow-mtop.cainiao.com/gw/mtop.cainiao.guoguo.nbnetflow.ads", { data: { result: [{ materialId: "39017" }] }, keep: 1 });
assert.strictEqual(JSON.stringify(out), "{}");
out = run("https://netflow-mtop.cainiao.com/gw/mtop.cainiao.guoguo.nbnetflow.ads", { data: { result: [{ materialId: "other" }] }, keep: 1 });
obj = JSON.parse(out.body);
assert.deepStrictEqual(JSON.parse(JSON.stringify(obj.data)), {});
assert.strictEqual(obj.keep, 1);

assert.strictEqual(JSON.stringify(run("https://example.com/other", { data: { keep: 1 } })), "{}");
console.log("CaiNiao-response ok");
