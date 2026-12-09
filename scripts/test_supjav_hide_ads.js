// supjav-hide-ads.js 自检：CSS 注入、第三方脚本剥离、window.open 守卫、幂等、非 HTML 透传。
const assert = require('assert');
const path = __dirname + '/supjav-hide-ads.js';

function run(body) {
  let out = null;
  global.$response = { body };
  global.$done = v => { out = v; };
  delete require.cache[require.resolve(path)];
  require(path);
  return out;
}

// 真实抓包片段：广告 SDK 用 // 协议相对地址，站点自身脚本用相对路径
const HTML = '<html><head><title>s</title>'
  + '<script src="/wp-content/themes/supjav2/static/js/base.js?ver=2.54.13"></script>'
  + '<script src="//40fx.djsalcbhew47.lol/Ub4IIk3.js" data-spots="322434"></script>'
  + '<script src="https://go.mnaspm.com/smartpop/abc.js"></script>'
  + '<script src="https://www.googletagmanager.com/gtag/js?id=G-X"></script>'
  + '<script src="https://challenges.cloudflare.com/turnstile.js"></script>'
  + '<script src="https://cdn2.tapioni.com/adgpt.js"></script>'
  + '</head><body><div class="movv-ad ad_1_1"></div></body></html>';

const res = run(HTML);
assert(res && res.body, '没有返回 body');
const out = res.body;

assert(out.includes('supjav-hide-ads'), 'CSS 没注入');
assert(out.indexOf('supjav-hide-ads') < out.indexOf('</head>'), 'CSS 必须在 </head> 之前');
assert(out.includes('[class*="movv-ad"]'), 'CSS 选择器缺失');
assert(out.includes('movv-ad ad_1_1'), '正文被改坏了');

assert(out.includes('supjav-guard'), 'window.open 守卫缺失');
assert(out.includes('return null'), '守卫没有拦截逻辑');

// 剥掉的是 <script> 标签本身，注释里保留了域名便于排查
assert(!/<script[^>]*djsalcbhew47/.test(out), '弹窗 SDK 没剥掉');
assert(!/<script[^>]*mnaspm/.test(out), 'mnaspm 脚本没剥掉');
assert(!/<script[^>]*tapioni/.test(out), 'tapioni 脚本没剥掉');
assert(out.includes('static/js/base.js'), '自家脚本被误删');
assert(out.includes('googletagmanager'), '统计被误删');
assert(out.includes('challenges.cloudflare.com'), 'Cloudflare 验证被误删（整站会打不开）');

assert.strictEqual(out.split('</head>').length, HTML.split('</head>').length, '</head> 数量变了');
assert.deepStrictEqual(run('{"ok":1}'), {}, '非 HTML 响应应 $done({})');
assert.deepStrictEqual(run(null), {}, 'null body 应 $done({})');
assert.deepStrictEqual(run(out), {}, '重复注入');

console.log('supjav-hide-ads ok');
