#!/usr/bin/env python3
"""校验生成的规则文件与插件。std lib only。

覆盖三类会静默出问题的地方：
  1. 语法：Loon 只认白名单里的规则类型，格式错了整份文件可能被跳过
  2. 语义：白名单里的业务域被拦 → 装上当天就坏支付/聊天
  3. 一致性：文件头声明条数与实际不符、重复行、插件与规则集不同源
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# 规则集文件不带策略（策略在订阅行末尾的 policy=REJECT 里）；插件规则必须带。
RULE_RE = re.compile(r"^DOMAIN-(SUFFIX|KEYWORD),([^,\s]+)(,REJECT)?$")
# TLD 允许纯字母，也允许 punycode（xn--…）。`mg.5pk`、`pgl.example0101` 这类
# 上游脏数据（数字开头/不是真实 TLD）不算合法域名，让校验拦住。
SUFFIX_RE = re.compile(
    r"^(?=.{4,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+([a-z]{2,}|xn--[a-z0-9-]+)$"
)

# 任一被拦就说明这版规则不能用。子域一并覆盖。
MUST_ALLOW = [
    "qq.com", "weixin.qq.com", "wechat.com",
    "alipay.com", "taobao.com", "tmall.com", "alicdn.com", "aliyuncs.com",
    "jd.com", "360buyimg.com", "pinduoduo.com", "meituan.com", "dianping.com",
    "bilibili.com", "hdslb.com", "douyin.com", "bytedance.com",
    "baidu.com", "bdstatic.com", "weibo.com", "sina.com.cn",
    "zhihu.com", "zhimg.com", "xiaohongshu.com", "xhscdn.com", "kuaishou.com",
    "apple.com", "icloud.com", "mzstatic.com", "gstatic.com", "googleapis.com",
    "github.com", "githubusercontent.com", "jsdelivr.net", "npmjs.com", "pypi.org",
    "microsoft.com", "windowsupdate.com", "msftconnecttest.com",
    "942645.xyz", "zhangjiner.com",
]


# 插件里必须出现的广告域（大厂 SDK / 联盟），少一条说明筛选逻辑坏了。
MUST_BLOCK = [
    "doubleclick.net", "googleadservices.com", "googlesyndication.com",
    "app-measurement.com", "pangolin-sdk-toutiao.com", "gdt.qq.com",
    "umeng.com", "adjust.com", "appsflyer.com", "adnxs.com",
    "tanx.com", "alimama.com", "bugly.qq.com",
]


def load_rules(path: Path):
    """返回 (rules, header_count_declared)；rules 是 [(type, value)]。"""
    rules, declared = [], None
    for line in path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s:
            continue
        if s.startswith("#"):
            m = re.search(r"规则数[：:]\s*(\d+)", s)
            if m:
                declared = int(m.group(1))
            continue
        m = RULE_RE.match(s)
        if m:
            rules.append((m.group(1), m.group(2)))
    return rules, declared


def check_rule_file(path: Path, strict_suffix: bool = True) -> list:
    errs = []
    if not path.exists():
        return [f"missing {path.name}"]
    rules, declared = load_rules(path)
    if not rules:
        return [f"{path.name}: 0 rules parsed"]

    seen = set()
    for t, v in rules:
        if (t, v) in seen:
            errs.append(f"duplicate: {t},{v}")
        seen.add((t, v))
        if "," in v or " " in v:
            errs.append(f"illegal char in value: {v}")
        if strict_suffix and t == "SUFFIX":
            if not SUFFIX_RE.match(v):
                errs.append(f"bad suffix: {v}")
            if v.count(".") == 0:
                errs.append(f"bare TLD blocked: {v}")
            if v.count(".") == 1 and v.split(".")[0] in ("com", "net", "org", "cn", "co", "gov"):
                errs.append(f"public-suffix-level blocked: {v}")

    if declared is not None and declared != len(rules):
        errs.append(f"declared {declared} != actual {len(rules)}")

    suffixes = {v for t, v in rules if t == "SUFFIX"}
    for host in MUST_ALLOW:
        for s in suffixes:
            if host == s or host.endswith("." + s):
                errs.append(f"business domain blocked: {s} covers {host}")
                break

    errs = errs[:20] + ([f"... {len(errs)-20} more"] if len(errs) > 20 else [])
    return errs


def check_plugin(path: Path) -> list:
    errs = []
    if not path.exists():
        return [f"missing {path.name}"]
    text = path.read_text(encoding="utf-8")
    for key in ("name", "desc", "author"):
        if not re.search(rf"^#!{key}\s*=\s*\S", text, re.M):
            errs.append(f"missing #!{key}")
    if re.search(r"^#!(openUrl|category)\s*=", text, re.M):
        errs.append("Stash-only header present")
    if "[MitM]" in text or "[Mitm]" in text:
        errs.append("插件不应带 MitM（纯域名规则）")
    sections = re.findall(r"^\[(\w+)\]$", text, re.M)
    for s in sections:
        if s not in {"Rule", "General", "Host", "Rewrite", "Script", "Mitm", "MitM", "Argument", "IP Rewrite"}:
            errs.append(f"unknown section [{s}]")

    body = text.split("[Rule]", 1)[-1]
    rules = [l.strip() for l in body.splitlines() if l.strip() and not l.startswith("#")]
    if not rules:
        errs.append("plugin has no rules")
    for r in rules:
        if not RULE_RE.match(r):
            errs.append(f"bad rule line: {r[:60]}")
            break

    # 插件是轻量档（full 的子集），不能拿 core.list 比条数。
    # 真正要守的两件事：不越界（⊆ full.list），以及大厂广告域确实在里面。
    full, _ = load_rules(ROOT / "rules" / "full.list")
    fullset = {v for _, v in full}
    vals = {r.split(",")[1] for r in rules if RULE_RE.match(r)}
    outside = vals - fullset
    if outside:
        errs.append(f"plugin 有 {len(outside)} 条不在 full.list 内，例：{sorted(outside)[:3]}")
    for must in MUST_BLOCK:
        if not any(must == v or v.endswith("." + must) for v in vals):
            errs.append(f"plugin 缺少必拦广告域: {must}")
    return errs


def main() -> int:
    failed = False
    checks = [
        ("rules/core.list", lambda: check_rule_file(ROOT / "rules" / "core.list")),
        ("rules/full.list", lambda: check_rule_file(ROOT / "rules" / "full.list")),
        ("rules/keyword.list", lambda: check_rule_file(ROOT / "rules" / "keyword.list", strict_suffix=False)),
        ("plugins/AdBlock-Core.lpx", lambda: check_plugin(ROOT / "plugins" / "AdBlock-Core.lpx")),
    ]
    for label, fn in checks:
        errs = fn()
        if errs:
            failed = True
            print(f"FAIL {label}")
            for e in errs:
                print(f"  - {e}")
        else:
            print(f"ok   {label}")

    for f in ("rules/core.list", "rules/full.list", "rules/keyword.list", "plugins/AdBlock-Core.lpx"):
        p = ROOT / f
        if p.exists():
            print(f"     {f}: {p.stat().st_size/1048576:.1f} MB")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
