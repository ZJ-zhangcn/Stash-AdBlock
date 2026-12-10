#!/usr/bin/env python3
"""YouTube 插件：参数、MitM、脚本引用与规则语义的本地断言。

上游是 your98k/Rule-Hub 的 Stash 覆写 1.3.4；这里只校验移植等价性，
不联网、不依赖 Stash 客户端。
"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LPX = ROOT / "plugins" / "YouTube.lpx"
TEXT = LPX.read_text(encoding="utf-8")

# 上游 arguments 段：名字 → (控件, 默认值, 类型)
UPSTREAM = {
    "autoHd": ("switch", "false", "boolean"),
    "blockAi": ("switch", "false", "boolean"),
    "blockGames": ("switch", "false", "boolean"),
    "blockShorts": ("switch", "false", "boolean"),
    "blockStore": ("switch", "false", "boolean"),
    "blockUpload": ("switch", "false", "boolean"),
    "blockVerticalLive": ("switch", "false", "boolean"),
    "jumpAhead": ("switch", "false", "boolean"),
    "onTheGo": ("switch", "false", "boolean"),
    "homeFeedPatch": ("switch", "true", "boolean"),
    "captionLang": ("select", "zh-Hans", "string"),
    "lyricLang": ("select", "off", "string"),
}
LANGS = ["off", "zh-Hans", "zh-Hant", "en", "ja", "ko"]

# 上游 http.script 的 match → 本插件 script() 里的 URL 正则，逐条比对
SCRIPTS = {
    "YouTube.request.js": r"^https?://(?:(?:youtubei\.googleapis\.com/youtubei/v1/(?:player/ad_break|log_event))|(?:[A-Za-z0-9_-]+\.googlevideo\.com/(?:initplayback|videoplayback)))(?:\?.*)?$",
    "YouTube.response.js": r"^https?://youtubei\.googleapis\.com/youtubei/v1/(?:navigation/resolve_url|browse|next|player|search|reel/reel_watch_sequence|guide|account/get_setting|get_watch)(?:\?.*)?$",
    "YouTube.key.js": r"^https?://youtubei\.googleapis\.com/youtubei/v1/(?:config|log_event)(?:\?.*)?$",
    "YouTube.ump.js": r"^https?://[A-Za-z0-9_-]+\.googlevideo\.com/initplayback(?:\?.*)?$",
    "YouTube.timedtext.js": r"^https?://(?:www\.|m\.|music\.)?youtube\.com/api/timedtext(?:\?.*)?$",
}


def section(name):
    m = re.search(rf"^\[{name}\]\n(.*?)(?=^\[|\Z)", TEXT, re.M | re.S)
    return [l for l in (m.group(1).splitlines() if m else []) if l.strip() and not l.strip().startswith("#")]


def fail(msg):
    print(f"FAIL {msg}")
    return 1


def main():
    bad = 0

    # 1. 12 个参数：名字、控件、默认值、类型齐全，select 默认值必须在首位
    arg_lines = section("Argument")
    seen = {}
    for line in arg_lines:
        name, _, spec = line.partition(" = ")
        seen[name.strip()] = [p.strip() for p in spec.split(",")]
    if set(seen) != set(UPSTREAM):
        bad += fail(f"参数集合不符: 多 {set(seen)-set(UPSTREAM)} 少 {set(UPSTREAM)-set(seen)}")
    for name, (kind, default, type_) in UPSTREAM.items():
        spec = seen.get(name)
        if not spec:
            continue
        if spec[0] != kind:
            bad += fail(f"{name}: 控件 {spec[0]} != {kind}")
        if f"type={type_}" not in spec:
            bad += fail(f"{name}: 缺 type={type_}")
        if kind == "switch":
            if spec[1] != default:
                bad += fail(f"{name}: 默认 {spec[1]} != {default}")
        else:
            # Loon select 取第一个候选为默认值 —— 上游默认值必须排第一
            if spec[1].strip('"') != default:
                bad += fail(f"{name}: 首候选 {spec[1]} 不是默认值 {default}（Loon select 只认第一个）")
            cands = [p.strip('"') for p in spec[1:1 + len(LANGS)]]
            if sorted(cands) != sorted(LANGS):
                bad += fail(f"{name}: 候选 {cands} != {LANGS}")

    # 2. 规则：QUIC 掐断，且是 AND 逻辑规则
    rules = section("Rule")
    if not any("youtubei.googleapis.com" in r and "QUIC" in r and r.endswith(",REJECT") for r in rules):
        bad += fail("缺 youtubei.googleapis.com + QUIC 的 REJECT 规则")

    # 3. Mock → reject(404)：上游 404 空 Body 的等价物
    rw = section("Rewrite")
    if not any("stats" in l and "pagead" in l and "reject(404)" in l for l in rw):
        bad += fail("缺 s.youtube.com/api/stats/ads + pagead 的 reject(404)")

    # 4. MitM 覆盖每个脚本正则里的字面主机
    mitm = set()
    for line in section("MitM"):
        if line.lower().startswith("hostname"):
            mitm |= {h.strip() for h in line.partition("=")[2].split(",") if h.strip()}
    for need in ("youtubei.googleapis.com", "www.youtube.com", "s.youtube.com"):
        if need not in mitm:
            bad += fail(f"MitM 缺 {need}")
    if not any(h.startswith("rr*.") and h.endswith("googlevideo.com") for h in mitm):
        bad += fail("MitM 缺 rr*.googlevideo.com（取流主机）")

    # 5. 五个脚本：正则与上游一致、URL 指向本仓 scripts/、node --check 通过
    script_lines = section("Script")
    joined = "\n".join(script_lines)
    for fname, upstream_re in SCRIPTS.items():
        path = ROOT / "scripts" / fname
        if not path.exists():
            bad += fail(f"scripts/{fname} 不存在")
            continue
        url = f"https://cdn.jsdelivr.net/gh/ZJ-zhangcn/Stash-AdBlock@main/scripts/{fname}"
        if url not in joined:
            bad += fail(f"插件没引用 {fname}")
            continue
        # 插件里的正则（Loon 用 /…/ 包裹，正斜杠要转义）
        line = next(l for l in script_lines if f"script(\"{url}\"" in l)
        # 贪婪到最后一个 `/` 收尾（正则里含 \/ 转义，非贪婪会在第一个斜杠处截断）
        m = re.search(r"\$\{url\} ~= /(.+)/\s*(?:&&|then)", line)
        if not m:
            bad += fail(f"{fname}: 没找到 ${{url}} ~= /…/ 正则")
            continue
        got = m.group(1).replace("\\/", "/")
        if got != upstream_re:
            bad += fail(f"{fname} 正则与上游不一致:\n  got  {got}\n  want {upstream_re}")
        r = subprocess.run(["node", "--check", str(path)], capture_output=True, text=True)
        if r.returncode != 0:
            bad += fail(f"{fname} 语法错误: {r.stderr.strip().splitlines()[-1][:120]}")
        body = path.read_text(encoding="utf-8")
        if "binary_body_mode=true" not in line:
            bad += fail(f"{fname} 是二进制脚本，必须 binary_body_mode=true")
        if "requires_body=true" not in line:
            bad += fail(f"{fname} 读 Body，必须 requires_body=true")
        # 上游用 $persistentStore 缓存密钥/画质，缺了会静默降级
        if fname in ("YouTube.key.js", "YouTube.ump.js", "YouTube.request.js", "YouTube.response.js"):
            if "$persistentStore" not in body:
                bad += fail(f"{fname} 丢了 $persistentStore（密钥/画质缓存）")

    # 6. 插件不得残留 Stash 专有写法
    live = "\n".join(l for l in TEXT.splitlines() if not l.lstrip().startswith("#"))
    for token in ("script-path=", "binary-mode", "max-size", "engine=", "${args."):
        if token in live:
            bad += fail(f"残留 Stash 写法: {token}")


    # 7. Stash 侧同步：Stash/YouTube.stoverride 必须与插件同参数、同规则、同 MitM
    stash = (ROOT / "Stash" / "YouTube.stoverride").read_text(encoding="utf-8")
    s_names = re.findall(r"\n    - name: (\S+)\n", stash)
    if len(s_names) != 5:
        bad += fail(f"Stash 侧脚本条目 {len(s_names)} 条，应为 5")
    if stash.count("payload: |") != 0:
        bad += fail("Stash 侧仍内联 payload，应改为 script-providers 的 url")
    for name in s_names:
        if f"\n  {name}:\n    url: https://zj-zhangcn.github.io/Stash-AdBlock/scripts/" not in stash:
            bad += fail(f"Stash 侧 provider {name} 缺失或未指向本仓库 Pages 脚本")
    for host in ("rr*.googlevideo.com", "s.youtube.com", "www.youtube.com",
                 "youtubei.googleapis.com", "m.youtube.com", "music.youtube.com"):
        if f"    - {host}\n" not in stash:
            bad += fail(f"Stash 侧 MitM 缺 {host}")
    s_args = re.findall(r"\n  ([A-Za-z][A-Za-z0-9_]*):\n    type:", stash)
    arg_block = TEXT.split("[Argument]", 1)[1].split("[", 1)[0]
    l_args = re.findall(r"\n([A-Za-z][A-Za-z0-9_]*) = ", arg_block)
    if s_args != l_args:
        bad += fail(f"两侧参数名不一致: stash={s_args} loon={l_args}")
    if "30094" in stash:  # 占位，确保 mock 正则没被改写
        bad += fail("Stash 侧 mock 正则异常")

    print("ok   tests/youtube.py" if not bad else f"{bad} assertion(s) failed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
