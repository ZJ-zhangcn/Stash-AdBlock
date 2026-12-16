// topwidgets-vip.js 自检：VIP 字段翻转、日期推远、无关布尔/数字不动、非 JSON 透传。
const assert = require('assert');
const path = require('path');
const SRC = path.join(__dirname, 'topwidgets-vip.js');

function run(body) {
  let out = null;
  global.$response = { body };
  global.$done = v => { out = v; };
  delete require.cache[require.resolve(SRC)];
  require(SRC);
  return out;
}

const payload = {
  ret: 0,
  msg: '',
  data: {
    userVipInfo: { level: 0, isValid: false, vipExpireTime: '2026-01-01 00:00:00', productId: '' },
    vipSubList: [],
    promotionStatus: false,
    setting: { isVIP: false, expirationTimestamp: 1767225600 },
    items: [{ isVip: false, expirationDate: '2026-01-01' }],
    banner: { hasSubscribedVIP: false },
  },
};

const res = run(JSON.stringify(payload));
assert(res && res.body, '没有返回 body');
const o = JSON.parse(res.body);
assert.strictEqual(o.data.userVipInfo.isValid, true, 'isValid');
assert.strictEqual(o.data.userVipInfo.vipExpireTime, '2099-12-31 00:00:00', 'vipExpireTime 应保留时分秒');
assert.strictEqual(o.data.setting.isVIP, true, 'isVIP');
assert.strictEqual(o.data.setting.expirationTimestamp, 4102444800, '秒级时间戳');
assert.strictEqual(o.data.items[0].isVip, true, 'isVip');
assert.strictEqual(o.data.items[0].expirationDate, '2099-12-31', 'expirationDate');
assert.strictEqual(o.data.banner.hasSubscribedVIP, true, 'hasSubscribedVIP');
assert.strictEqual(o.data.promotionStatus, false, '无关布尔被改了');
assert.strictEqual(o.data.userVipInfo.level, 0, 'level 被改了');
assert.strictEqual(o.data.userVipInfo.productId, '', 'productId 被改了');

const ms = run(JSON.stringify({ expirationTimestamp: 1767225600000 }));
assert.strictEqual(JSON.parse(ms.body).expirationTimestamp, 4102444800000, '毫秒时间戳');

assert.deepStrictEqual(run('not json'), {}, '非 JSON 应透传');
assert.deepStrictEqual(run(''), {}, '空 body 应透传');
assert.deepStrictEqual(run(null), {}, 'null body 应透传');

console.log('topwidgets-vip ok');
