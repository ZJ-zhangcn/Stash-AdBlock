#!/usr/bin/env python3
"""微信覆写：公众号广告字段两侧同口径，MitM 只碰 mp.weixin.qq.com。"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "Stash" / "WeChat.stoverride"
PLUGIN = ROOT / "plugins" / "WeChat.lpx"
JS = ROOT / "scripts" / "WeChat.getappmsgad.js"

fails = []


def fail(msg):
    fails.append(msg)
    return 1


def main() -> int:
    src = SRC.read_text(encoding="utf-8")
    lpx = PLUGIN.read_text(encoding="utf-8")
    js = JS.read_text(encoding="utf-8")

    # 1. 两个接口两侧都要覆盖
    for path in (src, lpx):
        for ep in ("getappmsgad", "relatedsearchword"):
            if ep not in path:
                fail(f"{path.name} 缺接口 {ep}")

    # 2. MitM 只允许 mp.weixin.qq.com，多一个就是多一片解密面
    for path in (src, lpx):
        hosts = re.findall(r"^\s*(?:hostname = |\- ')([^'\n=]+)", path, re.M)
        hosts = [h.strip().strip("'") for h in hosts]
        extra = [h for h in hosts if h and h != "mp.weixin.qq.com"]
        if extra:
            fail(f"{path.name} MitM 多了 {extra}")

    # 3. 广告字段口径：两个字段都清
    for token in ("advertisement_num = 0", "advertisement_info = []"):
        if token not in js:
            fail(f"脚本缺 {token}")
    if "JSON.parse($response.body)" not in js:
        fail("脚本没解析响应体")

    # 4. 两侧脚本指向同一份 JS
    if "scripts/WeChat.getappmsgad.js" not in src or "scripts/WeChat.getappmsgad.js" not in lpx:
        fail("两侧脚本地址不一致")
    if not JS.exists():
        fail("脚本文件不存在")

    # 5. 推荐搜索词走 mock 空 dict，不能误写成数组
    m = re.search(r"^\s*text: '([^']*)'", src, re.M)
    if not m or m.group(1) != "{}":
        fail("relatedsearchword 的 mock body 不是 {}")

    print("ok   tests/wechat.py" if not fails else "\n".join(f"FAIL {f}" for f in fails))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
