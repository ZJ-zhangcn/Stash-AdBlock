// 菜鸟响应层：只删除已知广告字段，解析失败或未命中时保持原响应。
(function () {
  const url = String(($request && $request.url) || "");
  const raw = $response && $response.body;
  if (typeof raw !== "string") return $done({});

  let obj;
  try { obj = JSON.parse(raw); } catch (e) { return $done({}); }
  let changed = false;

  function del(parent, key) {
    if (parent && Object.prototype.hasOwnProperty.call(parent, key)) {
      delete parent[key];
      changed = true;
    }
  }

  if (/app\.e2e\.engine\.page\.fetch(?:\?|$)/.test(url)) {
    const data = obj && obj.data && obj.data.data && obj.data.data.data;
    const mainSearch = data && data.mainSearch;
    const bizData = mainSearch && mainSearch.bizData;
    del(bizData, "searchContents");
    del(data, "operationList");
  } else if (/app\.e2e\.engine\.page\.fetch\.cn(?:\?|$)/.test(url)) {
    const data = obj && obj.data && obj.data.data;
    del(data, "banner");
    del(data, "activity");
    del(data, "vip");
  } else if (/longquan\.place\.getpageresourcecontent\.cn(?:\?|$)/.test(url)) {
    const map = obj && obj.data && obj.data.result && obj.data.result.placeContentMap;
    const place = map && map["780001"];
    del(place, "contentList");
  } else if (/nbnetflow\.ads(?:\?|$)/.test(url)) {
    const result = obj && obj.data && obj.data.result;
    const keep = Array.isArray(result) && result[0] && String(result[0].materialId) === "39017";
    if (!keep && obj && typeof obj === "object") {
      obj.data = {};
      changed = true;
    }
  }

  return changed ? $done({ body: JSON.stringify(obj) }) : $done({});
})();
