#!/usr/bin/env python3
"""沃尔玛规则：jq 能编译、删对该删的、缺字段原样返回；双侧 jq 逐字节一致。

字段判据来自 xingjiu29/Walmart 的 Walmart.js（2026-12-26），未做真机抓包，
样本按脚本用到的字段构造，验证逻辑而非响应结构。
python3 tests/walmart.py
"""
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
OVERRIDE = ROOT / "Stash" / "Walmart.stoverride"
PLUGIN = ROOT / "plugins" / "Walmart.lpx"
HOST = "api-hyper.walmartmobile.cn"


def rewrites() -> list[tuple[str, str]]:
    out = []
    for line in OVERRIDE.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^-\s*'(\^https[^ ]+) response-jq (.+)'\s*$", line.strip())
        if m:
            out.append((m.group(1), m.group(2)))
    return out


def run(prog: str, payload: Any) -> Any:
    r = subprocess.run(["jq", "-c", prog], input=json.dumps(payload),
                       capture_output=True, text=True)
    assert r.returncode == 0, f"jq 编译失败: {r.stderr}\nprog={prog[:140]}"
    return json.loads(r.stdout)


def prog_for(rws, needle: str) -> str:
    hits = [p for u, p in rws if needle in u.replace("\\", "")]
    assert len(hits) == 1, f"{needle}: 命中 {len(hits)} 条"
    return hits[0]


def loon_rewrites() -> list[tuple[str, str]]:
    out = []
    for line in PLUGIN.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^response if \$\{url\} ~= /(.+?)/ then response\.json\.jq\(`(.+)`\)$",
                     line.strip())
        if m:
            out.append((m.group(1), m.group(2)))
    return out


def check_loon_parity(rws) -> None:
    loon = loon_rewrites()
    assert len(loon) == len(rws), f"Stash {len(rws)} 条 vs Loon {len(loon)} 条"
    for (su, sp), (lu, lp) in zip(rws, loon):
        assert sp == lp, f"jq 不一致:\nStash={sp[:100]}\nLoon ={lp[:100]}"
        assert lu.replace("\\/", "/") == su, f"URL 正则不匹配: Stash={su} Loon={lu}"


def main() -> int:
    rws = rewrites()
    assert len(rws) == 5, f"期望 5 条 body-rewrite，实际 {len(rws)}"
    check_loon_parity(rws)

    src = OVERRIDE.read_text(encoding="utf-8")
    lpx = PLUGIN.read_text(encoding="utf-8")
    assert HOST in src and HOST in lpx
    for r in ("DOMAIN,api-hyper.walmartmobile.cn),(PROTOCOL,QUIC)",
              "DEST-PORT,443),(NOT,((PROTOCOL,HTTPS)))"):
        assert r in lpx, r

    # 1. CMS 模块：新人三单 / 营销图标行 / 调研 swiper 删，普通模块与非对象保留规则按上游（非对象也删）
    page = prog_for(rws, "/cms-web/frontapi/common/page/get")
    got = run(page, {"data": {"moduleList": [
        {"templateCode": "new-member-goods"},
        {"templateCode": "img-icon-nav", "name": "营销入口"},
        {"templateCode": "img-icon-nav", "name": "普通", "templateVariable": {"customName": "营销推广"}},
        {"templateCode": "img-icon-nav", "name": "分类"},
        {"templateCode": "swiper", "templateVariable": {"link": "https://survey.walmartmobile.cn/x"}},
        {"templateCode": "swiper", "templateVariable": {"link": "https://a.b"}},
        None, "x"]}})
    mods = got["data"]["moduleList"]
    assert len(mods) == 2 and mods[0]["name"] == "分类", mods
    assert mods[1]["templateVariable"]["link"] == "https://a.b", mods

    # 2. 搜索框填充词 → []
    assert run(prog_for(rws, "shadedWords/list"), {"data": ["a", "b"]}) == {"data": []}

    # 3. 搜索广告 → adInfos 空、onboardingTutorialList null
    got = run(prog_for(rws, "/search/ad/all"),
              {"data": {"adInfos": [1], "onboardingTutorialList": [1], "productList": [1]}})
    assert got == {"data": {"adInfos": [], "onboardingTutorialList": None, "productList": [1]}}

    # 4. 搜索发现词 → []
    assert run(prog_for(rws, "discovery-words/list"),
               {"data": {"discoveryWordList": ["a"], "keep": 1}}) == \
        {"data": {"discoveryWordList": [], "keep": 1}}

    # 5. 购物车推荐 → productList []
    assert run(prog_for(rws, "cart/recommend/list"),
               {"data": {"productList": [1], "keep": 1}}) == {"data": {"productList": [], "keep": 1}}

    # 6. 缺字段 / 非预期类型：不抛错；shadedWords 是上游的无条件 root.data=[]，其余原样返回
    for prog in (p for _, p in rws):
        run(prog, {})
        run(prog, {"data": []})
        if "moduleList" in prog:
            assert run(prog, {"data": {"moduleList": "x"}}) == {"data": {"moduleList": "x"}}
    assert run(prog_for(rws, "shadedWords/list"), {}) == {"data": []}

    print("walmart overrides ok (5 rewrites)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
