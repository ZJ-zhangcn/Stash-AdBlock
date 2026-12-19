// x.com 网页版时间线去推广（Safari / 主屏 Web App 生效；原生 App 走 api.x.com 且证书固定，碰不到）。
// 只改 GraphQL 响应里确实带广告标记的条目：entryId 含 promoted、itemContent.promotedMetadata、
// 趋势模块里 trend.promotedMetadata。游标、普通推文、模块内非广告趋势原样保留。
// 无广告时 $done({}) 不动响应，避免把正常响应改坏。
const body = $response && $response.body;
if (!body || body.indexOf('promoted') < 0) {
  $done({});
} else {
  let obj = null;
  try { obj = JSON.parse(body); } catch (e) {}
  if (!obj) {
    $done({});
  } else {
    let n = 0;
    const isAdTweet = (x) => !!(x && (x.promotedMetadata || (x.tweet && x.tweet.promotedMetadata)));

    // entries[] / moduleItems[] 通用：按条目级 + 模块内 item 级两层过滤
    const filterList = (list) => list.filter((e) => {
      if (!e || typeof e !== 'object') return true;
      if (typeof e.entryId === 'string' && e.entryId.indexOf('promoted') >= 0) { n++; return false; }
      const ic = e.content && e.content.itemContent;
      if (isAdTweet(ic)) { n++; return false; }
      if (ic && isAdTweet(ic.tweet_results && ic.tweet_results.result)) { n++; return false; }
      const mod = e.content && e.content.timelineModule;
      const items = mod ? mod.items : (e.content && e.content.items);
      if (Array.isArray(items)) {
        const kept = items.filter((it) => {
          const c = it && (it.item || it);
          const ad = (typeof it.entryId === 'string' && it.entryId.indexOf('promoted') >= 0) ||
                     (c && isAdTweet(c.itemContent)) ||
                     (c && c.trend && c.trend.promotedMetadata != null);
          if (ad) n++;
          return !ad;
        });
        if (mod) mod.items = kept; else e.content.items = kept;
        if (!kept.length) { n++; return false; }
      }
      return true;
    });

    const walk = (node) => {
      if (!node || typeof node !== 'object') return;
      if (Array.isArray(node)) { node.forEach(walk); return; }
      if (Array.isArray(node.entries)) node.entries = filterList(node.entries);
      if (Array.isArray(node.moduleItems)) node.moduleItems = filterList(node.moduleItems);
      Object.keys(node).forEach((k) => walk(node[k]));
    };

    walk(obj);
    $done(n ? { body: JSON.stringify(obj) } : {});
  }
}
