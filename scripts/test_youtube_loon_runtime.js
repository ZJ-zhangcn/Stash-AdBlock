/* 用 Loon 的全局变量模拟一次执行，确认五个脚本在 Loon 语义下不炸。
 * 只验证「能加载 + 参数为 Object 时主路径走得通 + $done 只调一次」，
 * 不校验 protobuf 业务结果（那要真机流量）。 */
const fs = require("fs");
const vm = require("vm");
const path = require("path");

const ROOT = path.resolve(__dirname, "..");
const ARGS = {
  autoHd: false, blockAi: false, blockGames: false, blockShorts: false,
  blockStore: false, blockUpload: false, blockVerticalLive: false,
  jumpAhead: false, onTheGo: false, homeFeedPatch: true,
  captionLang: "off", lyricLang: "off",
};

function run(script, globals) {
  const ctx = { done: 0, result: null, logs: [], store: {}, httpCalls: [] };
  const sandbox = {
    console: { log: (...a) => ctx.logs.push(a.join(" ")), error: (...a) => ctx.logs.push(a.join(" ")) },
    Uint8Array, ArrayBuffer, TextEncoder, TextDecoder, Promise, Date, Math, JSON, Error, String, Number,
    setTimeout: (fn) => { try { fn(); } catch {} return 0; },
    clearTimeout() {},
    btoa: (s) => Buffer.from(s, "binary").toString("base64"),
    atob: (s) => Buffer.from(s, "base64").toString("binary"),
    $done: (v) => { ctx.done += 1; ctx.result = v; },
    $loon: "iPhone15,2 18.0 3.5.1(1000)",
    $script: { name: "YouTube", startTime: new Date() },
    $persistentStore: {
      read: (k) => ctx.store[k] ?? null,
      write: (v, k) => { ctx.store[k] = v; return true; },
      remove() { return true; },
    },
    $httpClient: {
      get: (opts, cb) => { ctx.httpCalls.push(opts.url); cb("mock-offline", null, null); },
      post: (opts, cb) => { ctx.httpCalls.push(opts.url); cb("mock-offline", null, null); },
    },
    $notification: { post() {} },
    ...globals,
  };
  vm.createContext(sandbox);
  try {
    vm.runInContext(fs.readFileSync(path.join(ROOT, "scripts", script), "utf8"), sandbox, { timeout: 20000 });
  } catch (e) {
    ctx.error = String((e && e.message) || e);
  }
  return ctx;
}

const cases = [
  ["YouTube.request.js", {
    $argument: { autoHd: false },
    $request: { url: "https://rr3---sn-abc.googlevideo.com/initplayback?p=1", method: "POST",
      headers: { "content-length": "0" }, body: new Uint8Array() },
  }],
  ["YouTube.key.js", {
    $argument: null,
    $request: { url: "https://youtubei.googleapis.com/youtubei/v1/config", method: "POST", headers: {} },
    $response: { status: 200, headers: { "content-type": "application/json" },
      body: new TextEncoder().encode("{}") },
  }],
  ["YouTube.response.js", {
    $argument: { ...ARGS },
    $request: { url: "https://youtubei.googleapis.com/youtubei/v1/browse", method: "POST", headers: {} },
    $response: { status: 200, headers: { "content-type": "application/x-protobuf" }, body: new Uint8Array() },
  }],
  ["YouTube.ump.js", {
    $argument: { ...ARGS },
    $request: { url: "https://rr1---sn-abc.googlevideo.com/initplayback?x=1", method: "POST", headers: {} },
    $response: { status: 200, headers: {}, body: new Uint8Array() },
  }],
  ["YouTube.timedtext.js", {
    $argument: { captionLang: "off" },
    $request: { url: "https://www.youtube.com/api/timedtext?v=1&lang=en", method: "GET", headers: {} },
    $response: { status: 200, headers: { "content-type": "text/xml" }, body: "" },
  }],
];

(async () => {
  const runs = cases.map(([script, globals]) => [script, run(script, globals)]);
  // 脚本里 Promise/await 的收尾在微任务里，等一拍再断言
  await new Promise((res) => setTimeout(res, 100));
  let bad = 0;
  for (const [script, ctx] of runs) {
    if (ctx.error) { console.log(`FAIL ${script}: ${ctx.error}`); bad += 1; continue; }
    if (ctx.done !== 1) {
      console.log(`FAIL ${script}: $done 调用 ${ctx.done} 次  logs=${JSON.stringify(ctx.logs).slice(0, 300)}`);
      bad += 1;
      continue;
    }
    console.log(`ok   ${script}  done=1 result=${JSON.stringify(ctx.result)?.slice(0, 50)}`);
  }
  process.exit(bad ? 1 : 0);
})();
