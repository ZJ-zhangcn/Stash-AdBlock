#!/usr/bin/env python3
"""优酷覆写/插件：双端域名规则、MitM 主机、脚本入口一一对应，脚本本身有改动点。

python3 tests/youku.py
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OVERRIDE = ROOT / "Stash" / "Youku.stoverride"
PLUGIN = ROOT / "plugins" / "Youku.lpx"
SCRIPT = ROOT / "scripts" / "Youku.hide-ads.js"
SCRIPT_URL = "https://zj-zhangcn.github.io/Stash-AdBlock/scripts/Youku.hide-ads.js"

MITM = {
    "activity.youku.com", "dorangesource.alicdn.com", "yk-ssp.ad.youku.com",
    "ups.youku.com", "un-acs.youku.com", "youku-acs.m.taobao.com",
    "acs.youkuplay.com", "acs.youku.com", "acs.m.taobao.com",
}


def stash_parts(text):
    rules = re.findall(r"^  - '([^']+)'$", text.split("\nrules:\n", 1)[1].split("\nhttp:\n", 1)[0], re.M)
    mitm = re.findall(r"^    - '([^']+)'$", text.split("  mitm:\n", 1)[1].split("  script:\n", 1)[0], re.M)
    entries, cur = [], None
    for line in text.split("  script:\n", 1)[1].split("script-providers:", 1)[0].splitlines():
        s = line.strip()
        if s.startswith("- name:"):
            cur = {"name": s.split(":", 1)[1].strip().strip("'")}
            entries.append(cur)
        elif cur is not None and ":" in s:
            k, _, v = s.partition(":")
            cur[k.strip()] = v.strip().strip("'")
    return rules, mitm, entries


def loon_parts(text):
    rules = [l.strip() for l in text.split("[Rule]", 1)[1].split("[Script]", 1)[0].splitlines()
             if l.strip() and not l.strip().startswith("#")]
    mitm_line = [l for l in text.split("[MitM]", 1)[1].splitlines() if l.startswith("hostname")][0]
    mitm = [h.strip() for h in mitm_line.partition("=")[2].split(",") if h.strip()]
    scripts = []
    for line in text.split("[Script]", 1)[1].split("[MitM]", 1)[0].splitlines():
        m = re.match(r"^(http-request|http-response) (\S+) script-path=([^,]+),(.*)$", line.strip())
        if m:
            scripts.append({"kind": m.group(1), "match": m.group(2), "url": m.group(3),
                            "opts": m.group(4)})
    return rules, mitm, scripts


def main() -> int:
    stash_text = OVERRIDE.read_text(encoding="utf-8")
    loon_text = PLUGIN.read_text(encoding="utf-8")
    script_text = SCRIPT.read_text(encoding="utf-8")

    s_rules, s_mitm, s_scripts = stash_parts(stash_text)
    l_rules, l_mitm, l_scripts = loon_parts(loon_text)

    # 1. MitM 主机两边一致，且等于预期集合
    assert set(s_mitm) == set(l_mitm) == MITM, (sorted(s_mitm), sorted(l_mitm))

    # 2. 域名规则一致：Stash 去掉 no-track 后与 Loon 完全相等；
    #    Loon 多出来的只允许是 QUIC / 80 端口降级规则。
    s_norm = {r.replace(",no-track", "") for r in s_rules}
    l_domain = {r for r in l_rules if not r.startswith("AND,")}
    assert s_norm == l_domain, (sorted(s_norm - l_domain), sorted(l_domain - s_norm))
    assert not any(r.startswith("DOMAIN-SUFFIX,youku.com,") for r in l_rules), "不许整域拦 youku.com"
    for host in MITM:
        assert f"AND,((DOMAIN,{host}),(PROTOCOL,QUIC)),REJECT" in l_rules, f"缺 QUIC 降级: {host}"

    # 3. 脚本入口：Stash 7 条全部走同一 provider，Loon 7 条同一 URL，正则逐条对应
    assert len(s_scripts) == len(l_scripts) == 7, (len(s_scripts), len(l_scripts))
    assert SCRIPT_URL in stash_text and SCRIPT_URL in loon_text
    assert all(e["name"] == "youku-hide-ads" for e in s_scripts)
    for se, le in zip(s_scripts, l_scripts):
        assert se["match"].replace("/", "\\/") == le["match"], (se["match"], le["match"])
        want = "http-request" if se["type"] == "request" else "http-response"
        assert le["kind"] == want, (se, le)
        if se["type"] == "response":
            assert "requires-body=true" in le["opts"], le

    # 4. 关键规则在两边都在
    for rule in (
        "DOMAIN,ykad-gateway.youku.com,REJECT",
        "DOMAIN,ad.api.3g.youku.com,REJECT",
        "DOMAIN,ssp.iytcdn.com,REJECT",
        "DOMAIN-SUFFIX,ubixioe.com,REJECT",
        "DOMAIN-SUFFIX,adwangmai.com,REJECT",
        "DOMAIN-SUFFIX,voiceads.cn,REJECT",
    ):
        assert rule in s_norm and rule in l_domain, rule

    # 5. 两处脚本改动 + 大小写兼容的正则
    assert "wirelessrecommend\\.recommend\\//i.test(a)" in script_text
    assert "device\\/videoPageAd" in script_text
    assert "[Ww]ireless[Rr]ecommend" in stash_text and "[Ww]ireless[Rr]ecommend" in loon_text

    print("youku overrides ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
