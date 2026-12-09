// pornhub-hide-ads.js 自检：注入位置正确、幂等、非 HTML 原样透传。
const assert = require('assert');
const path = '/Users/zhangjin/Desktop/projects/Stash-AdBlock/scripts/pornhub-hide-ads.js';

function run(body) {
  let out = null;
  global.$response = { body };
  global.$done = v => { out = v; };
  delete require.cache[require.resolve(path)];
  require(path);
  return out;
}

const HTML = '<html><head><title>t</title></head><body><ins class="adsbytrafficjunky"></ins></body></html>';
const res = run(HTML);
assert(res && res.body, '没有返回 body');
assert(res.body.includes('pornhub-hide-ads'), 'CSS 没注入');
assert(res.body.indexOf('pornhub-hide-ads') < res.body.indexOf('</head>'), 'CSS 必须在 </head> 之前');
assert.strictEqual(res.body.split('</head>').length, HTML.split('</head>').length, '</head> 数量变了');
assert(res.body.includes('adsbytrafficjunky'), '原本内容丢了');

// 非 HTML：原样透传，不能破坏 JSON
assert.deepStrictEqual(run('{"ok":1}'), {}, '非 HTML 响应应 $done({})');
assert.deepStrictEqual(run(null), {}, 'null body 应 $done({})');

// 已经注入过就不再动
assert.deepStrictEqual(run(res.body), {}, '重复注入');

console.log('pornhub-hide-ads ok');
