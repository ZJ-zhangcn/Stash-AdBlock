#!/usr/bin/env python3
"""Google 地区域名覆写：两条 302 改写 + MitM 覆盖 + 两侧一致。"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "Stash" / "Google.stoverride"
PLUGIN = ROOT / "plugins" / "Google.lpx"

TARGET = "https://www.google.com"
# 仍然 200、需要自己重定向的
REDIRECT = ("google.com.hk", "google.cn")
# Google 官方已 301 / 就是 google.com 本身，不许被这条规则碰
UNTOUCHED = (
    "www.google.com",
    "www.google.co.jp",
    "www.google.co.uk",
    "www.google.com.tw",
)


def stash_rewrites(text: str) -> list[str]:
    return re.findall(r"^\s*- '([^']+)'\s*$", text.split("url-rewrite:", 1)[1], re.M)


def loon_rewrites(text: str) -> list[str]:
    body = text.split("[Rewrite]", 1)[1].split("[", 1)[0]
    return [l.strip() for l in body.splitlines() if l.strip() and not l.strip().startswith("#")]


def check() -> None:
    src = SRC.read_text(encoding="utf-8")
    lpx = PLUGIN.read_text(encoding="utf-8")

    s_rw, l_rw = stash_rewrites(src), loon_rewrites(lpx)
    assert len(s_rw) == len(REDIRECT) == len(l_rw), (s_rw, l_rw)

    # 两侧逐条一致。Stash 动作在末尾（pattern target 302），Loon 在中间（pattern 302 target）
    for s, l in zip(s_rw, l_rw):
        parts = s.split(" ")
        assert len(parts) == 3 and parts[1] == TARGET and parts[2] == "302", s
        assert l == f"{parts[0]} 302 {TARGET}", f"Loon 与 Stash 不一致: {s!r} vs {l!r}"

    # 每条 pattern 命中该域名任意路径，302 到 google.com 且保留路径；不碰其他 Google 域名
    for dom, rule in zip(REDIRECT, s_rw):
        pat = rule.split(" ")[0]
        rx = re.compile(pat)
        for url, want in (
            (f"https://www.{dom}/", f"{TARGET}/"),
            (f"https://{dom}/search?q=test", f"{TARGET}/search?q=test"),
            (f"http://www.{dom}/x", f"{TARGET}/x"),
        ):
            assert rx.match(url), f"{pat} 没命中 {url}"
            assert rx.sub(TARGET, url) == want, f"{url} -> {rx.sub(TARGET, url)}"
        for host in UNTOUCHED:
            assert not rx.match(f"https://{host}/"), f"{pat} 误伤 {host}"

    # MitM 必须覆盖两条规则打到的 host（apex + 通配），否则 HTTPS 改写静默不生效
    for path in (SRC, PLUGIN):
        text = path.read_text(encoding="utf-8")
        for dom in REDIRECT:
            assert dom in text and f"*.{dom}" in text, f"{path.name} MitM 缺 {dom}"


if __name__ == "__main__":
    check()
    print("ok   tests/google.py")
    sys.exit(0)
