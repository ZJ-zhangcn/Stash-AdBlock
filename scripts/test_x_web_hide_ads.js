// 自检：x-web-hide-ads.js 只删广告条目，不动普通推文/游标/正常趋势。
// node scripts/test_x_web_hide_ads.js
const fs = require('fs');
const path = require('path');
const src = fs.readFileSync(path.join(__dirname, 'x-web-hide-ads.js'), 'utf8');
const run = (body) => {
  let out = null;
  // eslint-disable-next-line no-new-func
  new Function('$response', '$done', src)({ body }, (o) => { out = o; });
  return out;
};
const assert = (c, m) => { if (!c) { console.error('FAIL: ' + m); process.exit(1); } };

const entry = (id, content) => ({ entryId: id, content });

// 1) HomeTimeline：推广条目、推广趋势、普通推文、游标
const home = {
  data: { home: { home_timeline_urt: { instructions: [
    { type: 'TimelineAddEntries', entries: [
      entry('promoted-tweet-123', { itemContent: { tweet_results: { result: { promotedMetadata: {} } } } }),
      entry('tweet-1', { itemContent: { tweet_results: { result: { legacy: { id_str: '1' } } } } }),
      entry('cursor-top-1', { entryType: 'TimelineTimelineCursor', value: 'abc' }),
      entry('trends-home', { timelineModule: { items: [
        { item: { trend: { name: '#广告', promotedMetadata: {} } } },
        { item: { trend: { name: '#正常' } } },
      ] } }),
    ] },
    { type: 'TimelineAddToModule', moduleItems: [
      { entryId: 'promoted-tweet-9', item: { itemContent: {} } },
      { entryId: 'tweet-2', item: { itemContent: { tweet_results: { result: { legacy: { id_str: '2' } } } } } },
    ] },
  ] } } },
};
let o = run(JSON.stringify(home));
assert(o && o.body, 'HomeTimeline 应该被改写');
let d = JSON.parse(o.body);
const es = d.data.home.home_timeline_urt.instructions[0].entries;
assert(!es.some((e) => e.entryId.startsWith('promoted')), '推广条目没删');
assert(es.some((e) => e.entryId === 'tweet-1'), '普通推文被误删');
assert(es.some((e) => e.entryId === 'cursor-top-1'), '游标被误删');
const trends = es.find((e) => e.entryId === 'trends-home').content.timelineModule.items;
assert(trends.length === 1 && trends[0].item.trend.name === '#正常', '趋势模块没只留正常趋势');
const mi = d.data.home.home_timeline_urt.instructions[1].moduleItems;
assert(!mi.some((e) => e.entryId.startsWith('promoted')) && mi.length === 1, 'AddToModule 广告没删/误删');

// 2) TweetDetail：详情页推广 + 模块内广告
const detail = { data: { threaded_conversation_with_injections_v2: { instructions: [
  { entries: [
    entry('tweet-3', { itemContent: { tweet_results: { result: {} } } }),
    entry('promoted-tweet-77', { itemContent: { promotedMetadata: {} } }),
    entry('conversation-module', { items: [
      { entryId: 'tweet-4', item: { itemContent: {} } },
      { entryId: 'promoted-tweet-88', item: { itemContent: {} } },
    ] }),
  ] },
] } } };
o = run(JSON.stringify(detail));
assert(o && o.body, 'TweetDetail 应该被改写');
d = JSON.parse(o.body);
const des = d.data.threaded_conversation_with_injections_v2.instructions[0].entries;
assert(!des.some((e) => e.entryId.startsWith('promoted')), '详情推广没删');
assert(des.find((e) => e.entryId === 'conversation-module').content.items.length === 1, '模块内推广没删干净');

// 3) 没有广告：不动响应
const clean = JSON.stringify({ data: { home: { home_timeline_urt: { instructions: [
  { entries: [entry('tweet-5', { itemContent: { tweet_results: { result: {} } } })] },
] } } } });
o = run(clean);
assert(o && !o.body, '无广告响应不该改写');

// 4) 非 JSON / 空 body：安全返回
assert(!(run('not json ') || {}).body, '坏 JSON 不该改写');

console.log('x-web-hide-ads ok (4 cases)');
