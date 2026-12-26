#!/usr/bin/env python3
"""淘宝：连接层广告域 + 固定版本响应脚本 + 15 个纯广告 mtop 接口回空壳，Stash/Loon 对齐。"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "Stash" / "Taobao.stoverride"
PLUGIN = ROOT / "plugins" / "Taobao.lpx"
SCRIPT_URL = "https://zj-zhangcn.github.io/Stash-AdBlock/scripts/Taobao.js"
MUST_HIT = {
    "h-adashx.ut.taobao.com", "click.mz.simba.taobao.com", "ulk.alimama.com",
    "tfc.alimama.com", "tanx.com", "adashx.m.taobao.com", "adashbc.ut.taobao.com",
    "adashxgc.ut.taobao.com", "mtl.alibaba-inc.com",
}
MITM = {"acs.m.taobao.com", "guide-acs.m.taobao.com", "trade-acs.m.taobao.com",
        "waimai-guide.ele.me", "poplayer.template.alibaba.com"}
MTOP_TEXT = '{"data":{},"ret":["SUCCESS::调用成功"],"v":"1.0"}'


def main() -> int:
    stash = SRC.read_text(encoding="utf-8")
    loon = PLUGIN.read_text(encoding="utf-8")

    # 1. 域名规则：9 条 REJECT，两侧一致（Loon 去掉 no-track 后逐条相等）
    rules = re.findall(r"^\s*- '([^']+)'\s*$", stash.split("\nrules:\n", 1)[1].split("\nscript-providers:", 1)[0], re.M)
    assert len(rules) == 9, rules
    assert all(r.endswith(",REJECT,no-track") for r in rules)
    assert all(any(h in r for r in rules) for h in MUST_HIT)
    l_domain = re.findall(r"^(?:DOMAIN(?:-SUFFIX)?,[^,]+,REJECT)$", loon, re.M)
    assert {r.replace(",no-track", "") for r in rules} == set(l_domain), (rules, l_domain)

    # 2. 脚本 pin 与入口
    assert SCRIPT_URL in stash and SCRIPT_URL in loon
    assert "script-providers:" in stash and "type: request" in stash and "type: response" in stash
    assert len(re.findall(r"^\s*- name: 'taobao-response'", stash, re.M)) == 3
    assert loon.count("script-path=" + SCRIPT_URL) == 5, loon.count("script-path=" + SCRIPT_URL)
    assert "http-request" in loon and loon.count("http-response") == 4

    # 3. MitM 主机两侧一致
    s_mitm = re.findall(r"^\s+- '([^']+)'$", stash.split("  mitm:\n", 1)[1].split("\n  mock:", 1)[0], re.M)
    l_mitm = [h.strip() for h in
              [l for l in loon.split("[MitM]", 1)[1].splitlines() if l.startswith("hostname")][0].partition("=")[2].split(",")]
    assert set(s_mitm) == set(l_mitm) == MITM, (s_mitm, l_mitm)
    for h in MITM:
        assert f"AND,((DOMAIN,{h}),(PROTOCOL,QUIC)),REJECT" in loon, h

    # 4. 15 个 mock：Stash 15 条 match，Loon 15 条 response.body.mock；mtop 回成功空壳，poplayer 回 {}
    s_mock = stash.split("\n  mock:\n", 1)[1].split("\n  script:", 1)[0]
    assert len(re.findall(r"^\s+- match: '", s_mock, re.M)) == 15
    assert s_mock.count(MTOP_TEXT) == 14 and "text: '{}'" in s_mock
    l_mock = [l for l in loon.splitlines() if l.startswith("response if ${url} ~= /") and "response.body.mock" in l]
    assert len(l_mock) == 15, len(l_mock)
    assert sum(MTOP_TEXT in l for l in l_mock) == 14
    for pat in ("splash\\.awesome\\.get", "secondfloor\\.getconfig", "popup\\.control",
                "social\\.pop\\.get", "assistant\\.float\\.get", "pop\\.fatigue\\.record",
                "tbet\\.(?:send|floatrodassetquery)", "query\\.user\\.growth", "queryadvertisement",
                "netflow\\.ads\\.show", "replyexpose\\.batch", "taouser\\.expose\\.mreply",
                "getnextpopupforidentitycode", "queryusergrowthadvertise", "poplayer\\.template\\.alibaba\\.com"):
        assert pat in s_mock and any(pat in l for l in l_mock), pat

    # 5. Loon 侧必须有 header 改写（Stash 默认解压，不需要）
    assert loon.count("header-replace Accept-Encoding gzip") == 1
    assert loon.count("header-del available-dictionary Available-Dictionary x-zstd X-Zstd") == 1
    assert "no-track" not in loon

    # 6. 21 个开关：Loon [Argument] 与 Stash arguments 键名一致，且覆盖脚本 ARG_KEYS
    script = (ROOT / "scripts" / "Taobao.js").read_text(encoding="utf-8")
    keys = re.findall(r'"([a-z0-9_]+)"', script.split("const ARG_KEYS = [", 1)[1].split("];", 1)[0])
    assert len(keys) == 21, len(keys)
    l_args = re.findall(r"^([a-z0-9_]+) = switch,true,type=boolean,tag=", loon, re.M)
    s_args = re.findall(r"^  ([a-z0-9_]+):$", stash.split("arguments:", 1)[1].split("\nhttp:", 1)[0], re.M)
    assert l_args == keys, (l_args, keys)
    assert s_args == keys, (s_args, keys)
    print("taobao overrides ok (9 domain rules + 15 mocks + pinned response script)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
