"""拼多多：QUIC 降级、广告主机、接口净化与 Stash/Loon 对齐。"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STASH = ROOT / "Stash" / "PDD.stoverride"
LOON = ROOT / "plugins" / "PDD.lpx"


def stash_rules(text):
    return [x for x in re.findall(r"^\s*- '([^']+)'\s*$", text.split("rules:", 1)[1].split("http:", 1)[0], re.M)]


def hit(rule, url):
    if rule.startswith("DOMAIN,"):
        return url.split("/", 3)[2] == rule.split(",")[1]
    if rule.startswith("AND,"):
        return False
    return False


def main():
    s = STASH.read_text(encoding="utf-8")
    l = LOON.read_text(encoding="utf-8")
    rs = stash_rules(s)
    for host in ("titan.pinduoduo.com", "xg.pinduoduo.com", "apm.pinduoduo.com", "th-b.pinduoduo.com", "ta.pinduoduo.com"):
        assert any(hit(r, "https://" + host + "/x") for r in rs), host
    assert "AND,((DOMAIN,api.pinduoduo.com),(PROTOCOL,QUIC)),REJECT" in rs
    assert "api.pinduoduo.com" in s and "hostname = api.pinduoduo.com" in l
    loon_plain = l.replace("\\/", "/").replace("\\?", "?")
    for marker in (
        "api/alexa/homepage/hub",
        "api/philo/personal/hub",
        "api/oak/integration/render",
        "search_hotquery",
        "order/",
        "order_list_v4",
    ):
        assert marker in s and marker in loon_plain, marker
    assert "response.json.jq" in l and "no-track" not in l
    assert "cappuccino/splash" in s and "cappuccino/splash" in l, "缺开屏 splash 规则"
    assert "goods_detail_coupon_price_popup" in s and "goods_detail_coupon_price_popup" in l
    assert "去不了广告" not in s and "只拦拼多多曝光" not in s
    print(f"pdd overrides ok ({len(rs)} domain/logic rules)")


if __name__ == "__main__":
    main()
