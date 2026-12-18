const assert = require("assert");
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const src = fs.readFileSync(path.join(__dirname, "12306-request.js"), "utf8");
function run(url, body, headers) {
  let out;
  vm.runInNewContext(src, {
    $request: { url, body: body || "", headers: headers || {} },
    $done: (value) => { out = value; },
  });
  return out;
}

let out = run("https://ad.12306.cn/ad/ser/getAdList", JSON.stringify({ placementNo: "0007" }));
assert.strictEqual(out.response.status, 200);
let body = JSON.parse(out.response.body);
assert.strictEqual(body.materialsList[0].filePath, "#");
assert.strictEqual(body.advertParam.skipTime, 1);

out = run("https://ad.12306.cn/ad/ser/getAdList", JSON.stringify({ placementNo: "G0054" }));
assert.deepStrictEqual(JSON.parse(out.response.body).materialsList, [{}]);

out = run("https://ad.12306.cn/ad/ser/getAdList", JSON.stringify({ placementNo: "other" }));
assert.deepStrictEqual(JSON.parse(out.response.body), { code: "00", message: "0" });

out = run("https://mobile.12306.cn/otsmobile/app/mgs.htm", "", { "Operation-Type": "com.cars.otsmobile.newHomePageBussData" });
assert.strictEqual(out.response.status, 204);
assert.strictEqual(out.response.body, "");
assert.strictEqual(JSON.stringify(run("https://mobile.12306.cn/otsmobile/app/mgs.htm", "", { "operation-type": "other" })), "{}");

console.log("12306-request ok");