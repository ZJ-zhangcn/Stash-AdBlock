// 铁路12306 请求层：开屏广告列表给最小可渲染空素材；首页网关只处理精确 operation-type。
(function () {
  const req = $request || {};
  const url = String(req.url || "");

  function response(body, status) {
    return $done({
      response: {
        status: status || 200,
        headers: { "Content-Type": "application/json" },
        body: body,
      },
    });
  }

  if (/\/ad\/ser\/getAdList$/.test(url)) {
    let input = {};
    try {
      input = JSON.parse(req.body || "{}");
    } catch (e) {
      try { input = JSON.parse(decodeURIComponent(req.body || "{}")); } catch (_) {}
    }

    const placement = String(input.placementNo || "");
    if (placement === "0007") {
      return response(JSON.stringify({
        materialsList: [{ billMaterialsId: "1", filePath: "#", creativeType: 1 }],
        advertParam: { skipTime: 1 },
      }));
    }
    if (placement === "G0054") {
      return response(JSON.stringify({ code: "00", materialsList: [{}] }));
    }
    return response(JSON.stringify({ code: "00", message: "0" }));
  }

  if (/\/otsmobile\/app\/mgs(?:\/mgw)?\.htm$/.test(url)) {
    const headers = req.headers || {};
    let operation = "";
    Object.keys(headers).some(function (key) {
      if (key.toLowerCase() === "operation-type") {
        operation = String(headers[key] || "");
        return true;
      }
      return false;
    });
    if (operation === "com.cars.otsmobile.newHomePageBussData") {
      return response("", 204);
    }
  }

  return $done({});
})();