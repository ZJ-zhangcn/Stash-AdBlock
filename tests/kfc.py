#!/usr/bin/env python3
"""肯德基去广告：广告服务 / 广告 A/B / 跟踪域全覆盖、业务域零误伤、双侧一致。

判据：肯德基 6.41.0 脱壳 IPA（com.yum.kfc.brand，SUPER_APP）静态审计 ——
原生 dynamicad 接口串（/api/app6/pop、/api/app5/homepage/ai/popup、
/api/homePage/v3/personalAd、/api/ai/v2/fixed/feeds-fixed…）、4 个 RN bundle 的
/capsule/ad、/ordering/ad、/payad/ad、/appAd5，以及 abtest/kfc/adRouter、
tracking.kfc.com.cn/exchange/api/collect/app/subscribe、TalkingData trackingprd.hwwt8.com。
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "Stash" / "KFC.stoverride"
PLUGIN = ROOT / "plugins" / "KFC.lpx"

# 必须拦的广告 / 跟踪域（每个都在包内有出处）
MUST_HIT = {
    "dynamicad.kfc.com.cn": "动态广告服务（app6/pop、personalAd、capsule/ad、payad/ad…）",
    "abplatform.yumchina.com": "广告 A/B 路由 abtest/kfc/adRouter",
    "tracking.kfc.com.cn": "事件采集 /exchange/api/collect/app/subscribe",
    "tracking.pizzahut.com.cn": "多品牌共用事件采集域",
    "trackingprd.hwwt8.com": "TalkingData App Analytics 上报",
}

# 绝不能碰：肯德基业务域 + 同域里明确不拦的跟踪 / 测试域
MUST_NOT_BLOCK = (
    "kfc.com.cn", "www.kfc.com.cn", "login.kfc.com.cn", "authlogin.kfc.com.cn",
    "mkt.kfc.com.cn", "appcommon.kfc.com.cn", "appcamp.kfc.com.cn",
    "appcoupon.kfc.com.cn", "apporder.kfc.com.cn", "appprime.kfc.com.cn",
    "apppay.kfc.com.cn", "res.kfc.com.cn", "sares.kfc.com.cn", "resmkt.kfc.com.cn",
    "appmall.kfc.com.cn", "kfcapp.cn", "applogin.kfcapp.cn", "yumchina.com",
    "mclient.alipay.com", "sdkgw.map.qq.com",
    "tdynamicad.kfc.com.cn", "log.geetest.com", "fp.hwwt8.com",
)


def stash_rules(text: str) -> list[str]:
    body = text.split("\nrules:", 1)[1]
    if "\nhttp:" in body:
        body = body.split("\nhttp:", 1)[0]
    return re.findall(r"^\s*- '([^']+)'\s*$", body, re.M)


def loon_rules(text: str) -> list[str]:
    out = []
    for line in text.splitlines():
        line = line.strip()
        if line.startswith(("DOMAIN,", "DOMAIN-SUFFIX,")):
            out.append(line)
    return out


def hit(rule: str, host: str) -> bool:
    parts = rule.split(",")
    if not rule.startswith(("DOMAIN,", "DOMAIN-SUFFIX,")):
        return False
    kind, target = parts[0], parts[1]
    if len(parts) < 3 or parts[2] != "REJECT":
        return False
    if kind == "DOMAIN":
        return host == target
    return host == target or host.endswith("." + target)


def rewrites(text: str) -> list[tuple[str, str]]:
    out = []
    for line in text.splitlines():
        m = re.match(r"^-\s*'(\^https[^ ]+) response-jq (.+)'\s*$", line.strip())
        if m:
            out.append((m.group(1), m.group(2)))
    return out


def loon_rewrites(text: str) -> list[tuple[str, str]]:
    out = []
    for line in text.splitlines():
        m = re.match(r"^response if \$\{url\} ~= /(.+?)/ then response\.json\.jq\(`(.+)`\)$", line.strip())
        if m:
            out.append((m.group(1), m.group(2)))
    return out


def run(prog: str, payload) -> object:
    import json
    import subprocess
    r = subprocess.run(["jq", "-c", prog], input=json.dumps(payload), capture_output=True, text=True)
    assert r.returncode == 0, f"jq 编译失败: {r.stderr}\nprog={prog[:140]}"
    return json.loads(r.stdout)


def prog_for(rws, needle: str) -> str:
    hits = [p for u, p in rws if needle in u]
    assert len(hits) == 1, f"{needle}: 命中 {len(hits)} 条"
    return hits[0]


def main() -> int:
    src = SRC.read_text(encoding="utf-8")
    lpx = PLUGIN.read_text(encoding="utf-8")
    rs = stash_rules(src)

    # 规则：5 条纯 DOMAIN REJECT
    assert len(rs) == 5, f"期望 5 条规则，实际 {len(rs)}: {rs}"
    for r in rs:
        parts = r.split(",")
        assert len(parts) == 4 and parts[0] == "DOMAIN", f"规则格式不对: {r}"
        assert parts[2] == "REJECT" and parts[3] == "no-track", f"规则策略不对: {r}"

    for h, why in MUST_HIT.items():
        assert any(hit(r, h) for r in rs), f"没覆盖 {why}: {h}"
    for h in MUST_NOT_BLOCK:
        assert not any(hit(r, h) for r in rs), f"误拦业务域: {h}"

    # 2026-12-26 起有 http: 段：res.kfc.com.cn 广告配置等 14 条 jq 改写，双侧逐字节一致
    rws = rewrites(src)
    assert len(rws) == 14, f"期望 14 条 body-rewrite，实际 {len(rws)}"
    loon_rws = loon_rewrites(lpx)
    assert len(loon_rws) == len(rws)
    for (su, sp), (lu, lp) in zip(rws, loon_rws):
        assert sp == lp, f"jq 不一致:\nStash={sp[:90]}\nLoon ={lp[:90]}"
        assert lu.replace("\\/", "/") == su, (su, lu)
    for h in ("res.kfc.com.cn", "map.kfc.com.cn", "delivery.4008823823.com.cn",
              "rnorder.kfc.com.cn", "aiagent.kfc.com.cn"):
        assert f"'{h}'" in src or f"'{h}'" in src, h
        assert f"AND,((DOMAIN,{h}),(PROTOCOL,QUIC)),REJECT" in lpx, h

    # jq 语义：开屏删 splash_screen、AI 气泡清空、点餐推荐回空壳、bootstrap 广告位递归删
    got = run(prog_for(rws, "configuration/index"), {"splash_screen": {"a": 1}, "keep": 1})
    assert got == {"keep": 1}, got
    got = run(prog_for(rws, "aiagent/getUserWelcome"),
              {"data": {"quickText": "x", "openText": "y", "welcomeText": "z",
                        "showMenuTips": True, "keep": 1}})
    assert got == {"data": {"quickText": "", "openText": "", "welcomeText": "",
                            "showMenuTips": False, "keep": 1}}, got
    got = run(prog_for(rws, "magicCube"), {"code": 1, "data": {"bannerList": [1]}})
    assert got["code"] == 0 and got["data"]["bannerList"] == [] and got["data"]["productList"] == []
    got = run(prog_for(rws, "apphome6"),
              {"a": {"bootstrapad": 1, "keep": 2},
               "l": [{"positionType": "app6_bootstrapAd"}, {"positionType": "normal"}]})
    assert got == {"a": {"keep": 2}, "l": [{"positionType": "normal"}]}, got
    got = run(prog_for(rws, "kfc(?:Delivery|Preorder)Config"),
              {"body": {"data": {"searchMenuWords": [1], "searchTerm": "x", "keep": 1}}})
    assert got == {"body": {"data": {"keep": 1}}}, got
    got = run(prog_for(rws, "CRM/kfcad/pop/"), {"any": 1})
    assert got == {}
    for _, prog in rws:
        run(prog, {})
        run(prog, {"data": []})

    # 双侧逐条一致（只差 Stash 专有 ,no-track）
    lp = loon_rules(lpx)
    assert len(lp) == len(rs), f"Stash {len(rs)} 条 vs Loon {len(lp)} 条"
    for s, l in zip(rs, lp):
        assert l == s.replace(",no-track", ""), f"不一致: Stash={s} Loon={l}"

    print(f"kfc overrides ok ({len(rs)} rules, {len(MUST_HIT)} ad/tracking hosts hit, "
          f"{len(MUST_NOT_BLOCK)} biz intact, {len(rws)} jq rewrites)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
