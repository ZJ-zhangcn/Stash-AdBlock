#!/usr/bin/env python3
"""美团：广告端点、底栏配置接口、业务边界与 Stash/Loon 一致性。"""
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent
STASH = ROOT / "Stash" / "Meituan.stoverride"
PLUGIN = ROOT / "plugins" / "Meituan.lpx"

MUST_HIT = (
    "https://adapi.waimai.meituan.com/adhub/v1/getAds",
    "https://adhub-cloud.sankuai.com/adhub/v1/getAds",
    "https://marketing.waimai.meituan.com/marketing/appbeh/getruleidsbyuserid",
    "https://api-promotion.meituan.com/v1/adverts/batch/details?scene=home",
    "https://api-promotion.meituan.com/v1/adverts/details?scene=home",
    "https://mtmessage.meituan.com/api/banner/pullBanner?scene=home",
    "https://mtmessage.meituan.com/api/banner/bannerCheck?scene=home",
    "https://mtmessage.meituan.com/api/banner/queryAllStyleAndRules?scene=home",
    "http://mapi.meituan.com/general/platform/mtlist/couponbanner.bin",
    "https://mop.meituan.com/api/entryModule/startupPicture?scene=startup",
    "https://wmapi-mt.meituan.com/mtapi/marketing/appbeh/report_async?scene=home",
    "https://contents.meituan.com/commerce/launch/ad/getAdDependentInfo",
    "http://mapi.meituan.com/baymax/mtbizer/mtdealad.bin",
    "https://apihotel.meituan.com/campaigns/v1/adverts/batch/details",
    "https://apitrip.meituan.com/freetour/api/ad/common",
    "https://apitrip.meituan.com/aes/trip/ad/cpc",
    "https://apitrip.meituan.com/meilv/trade/ticket/user/order/query/hit/advertisements?source=order",
    "http://m.api.dianping.com/baymax/adbrand/bannerad.bin?slot=home",
    "http://mapi.dianping.com/baymax/adrec/getrecads.bin?slot=home",
    "http://mapi.dianping.com/baymax/getslotads.bin?slot=trade",
    "http://mapi.dianping.com/mapi/joy/adlist.joy?city=1",
    "http://mapi.dianping.com/mapi/mtoverseaschannel/adinfo.mtoverseas?channel=home",
    "https://ad.maoyan.com/api/position/detail?position=home",
    "https://apimobile.meituan.com/aggroup/indexTab?cityid=1",
    "https://gaea.meituan.com/mop/entry/indexTabSign?cityid=1",
)
MUST_PASS = (
    "https://apitrip.meituan.com/meilv/trade/ticket/api/price_stock/query/v6",
    "https://apitrip.meituan.com/meilv/trade/ticket/user/recommend/query/v2",
    "https://apitrip.meituan.com/meilv/trade/ticket/user/order/query/hit/advertisementsExtra",
    "https://apihotel.meituan.com/coresearch/v2/hotel/list",
    "https://apimobile.meituan.com/dsp/lp/mixerlp/sendPrize",
    "https://apimobile.meituan.com/dsp/newuser/list/1",
    "https://aop.meituan.com/api/entry/indexLayer",
    "http://mapi.dianping.com/baymax/user/profile",
    "http://mapi.dianping.com/baymax/getslotads.bin.backup",
    "https://mapi.dianping.com/baymax/getslotads.bin",
    "https://mapi.meituan.com/baymax/mtbizer/mtdealad.bin",
    "https://api-promotion.meituan.com/v1/promotion/details?scene=home",
    "https://mtmessage.meituan.com/api/banner/pullBannerExtra?scene=home",
    "https://mapi.meituan.com/general/platform/mtlist/couponlist.bin",
    "https://mop.meituan.com/api/entryModule/other",
    "https://wmapi-mt.meituan.com/mtapi/marketing/appbeh/getruleidsbyuserid2",
    "https://ad.maoyan.com/api/position/detail-extra",
    "http://ad.maoyan.com/api/position/detail",
    "https://apimobile.meituan.com/aggroup/indexTabExtra?cityid=1",
    "https://apimobile.meituan.com/aggroup/indexTab/extra?cityid=1",
    "https://gaea.meituan.com/mop/entry/indexTabSignExtra?cityid=1",
    "https://gaea.meituan.com/mop/entry/indexTabSign/extra?cityid=1",
)


def stash_rules(text):
    body = re.split(r"(?m)^http:", text.split("rules:", 1)[1], maxsplit=1)[0]
    return re.findall(r"^\s*- '([^']+)'\s*$", body, re.M)


def loon_rules(text):
    return [line.strip() for line in text.splitlines()
            if re.match(r"^(URL-REGEX|DOMAIN),", line.strip())]


def hit(rule, url):
    kind, pattern, action = rule.split(",", 2)[:3]
    if action.split(",", 1)[0] != "REJECT":
        return False
    if kind == "DOMAIN":
        return urlsplit(url).hostname == pattern
    if kind == "URL-REGEX":
        return re.search(pattern, url) is not None
    return False


def main():
    stash_text = STASH.read_text(encoding="utf-8")
    loon_text = PLUGIN.read_text(encoding="utf-8")
    stash, loon = stash_rules(stash_text), loon_rules(loon_text)
    assert len(stash) == len(loon), f"Stash {len(stash)} 条 vs Loon {len(loon)} 条"
    assert all(r.split(",", 2)[2].startswith("REJECT") for r in stash), stash
    assert all(r.split(",", 2)[2] == "REJECT" for r in loon), loon

    probes = MUST_HIT + MUST_PASS
    for url in MUST_HIT:
        assert any(hit(r, url) for r in stash), f"Stash 未覆盖: {url}"
        assert any(hit(r, url) for r in loon), f"Loon 未覆盖: {url}"
    for url in MUST_PASS:
        assert not any(hit(r, url) for r in stash), f"Stash 误拦业务/非目标请求: {url}"
        assert not any(hit(r, url) for r in loon), f"Loon 误拦业务/非目标请求: {url}"
    for s, l in zip(stash, loon):
        assert [hit(s, u) for u in probes] == [hit(l, u) for u in probes], \
            f"Stash/Loon 语义不一致: {s} <> {l}"

    mitm = re.findall(r"^\s*-\s*'([^']+)'\s*$", stash_text.split("mitm:", 1)[1], re.M)
    assert set(mitm) == {"contents.meituan.com", "apihotel.meituan.com",
                         "apitrip.meituan.com", "ad.maoyan.com",
                         "api-promotion.meituan.com", "mtmessage.meituan.com",
                         "apimobile.meituan.com", "gaea.meituan.com",
                         "mop.meituan.com", "wmapi-mt.meituan.com"}, mitm

    sys.path.insert(0, str(ROOT))
    from check import check_plugin
    errors = check_plugin(PLUGIN)
    assert not errors, "\n".join(errors)
    print(f"meituan overrides ok ({len(stash)} rules)")


if __name__ == "__main__":
    main()
