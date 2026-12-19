#!/usr/bin/env python3
"""Discord 去广告：广告归因域全覆盖、业务域零误伤、Quests/Ads 重写命中、双侧一致。

判据：Discord 359.0 脱壳 IPA（com.hammerandchisel.discord）静态审计 ——
main.jsbundle 的 modules/ads/*、Phoenix 的 libdiscord_ops_quests，以及
discord-userdoccers/quests.mdx、Masterain98/discord-quest-helper 的
GET /api/v9/quests/decision|get-decisions；归因域来自 Adjust 链接与 AppsFlyer SDK 常量。
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "Stash" / "Discord.stoverride"
PLUGIN = ROOT / "plugins" / "Discord.lpx"

# 必须拦的归因 / 跟踪域（每个都在包内有出处）
MUST_HIT = {
    "app.adjust.com": "Adjust 归因链接（app.adjust.com/bdyga9?campaign=）",
    "app.appsflyer.com": "AppsFlyer SDK 默认域",
    "attr.appsflyer.com": "AppsFlyer 激活回传（https://%@attr.%@）",
    "gcdsdk.appsflyer.com": "AppsFlyer GCD SDK 上报",
    "monitorsdk.appsflyer.com": "AppsFlyer 监控",
    "att.appsflyersdk.com": "AppsFlyer SKAN / ATT 回传（appsflyersdk.com）",
}

# 绝不能碰：Discord 业务域 + 明确不该拦的域
MUST_NOT_BLOCK = (
    "discord.com", "www.discord.com", "ptb.discord.com", "canary.discord.com",
    "discordapp.com", "cdn.discordapp.com", "media.discordapp.net",
    "discord.gg", "discord.gift", "discord.status",
    "docs.discord.com", "support.discord.com", "creator-support.discord.com",
    "gateway.discord.gg", "discord.com/api",
    "hcaptcha.com", "api.braintreegateway.com", "js.stripe.com",
    "paypal.com", "sentry.io", "discord.tools",
)

# 要命中 url-rewrite 的真实 Quests / Ads 请求
HIT_URLS = (
    "https://discord.com/api/v9/quests/decision?placement=2&client_ad_session_id=a",
    "https://discord.com/api/v9/quests/get-decisions?placement=2&num_decisions_requested=1",
    "https://discord.com/api/v9/quests/earned-decision?quest_ids=1&content=0",
    "https://discord.com/api/v9/quests/@me",
    "https://discord.com/api/v10/quests/@me/claimedQuests",
    "https://discord.com/api/v9/quests/1234567890/heartbeat",
    "https://discord.com/api/v9/quests/1234567890/claim-reward",
    "https://discord.com/api/v9/quests/preview?ad_creative_ids=1",
    "https://discord.com/api/v9/ads/creatives/123/preview/delivery-state",
    "https://discord.com/api/v9/ads/creatives/preview/delivery-state",
    "https://discord.com/api/v9/ads/ios-attributions/sign-payload",
    "https://discord.com/api/v9/quests",
)

# 同主机但不能被重写误伤的正常接口
NEGATIVE_URLS = (
    "https://discord.com/api/v9/users/@me",
    "https://discord.com/api/v9/channels/123/messages",
    "https://discord.com/api/v9/science",
    "https://discord.com/api/v9/track",
    "https://discord.com/api/v9/auth/login",
    "https://discord.com/api/v9/channels/123/attachments",
    "https://discord.com/api/v9/questsx/decision",
    "https://discord.com/api/v9/my-quests/decision",
    "https://discord.com/quest-home",
    "https://discord.com/api/v9/application-directory/applications/1",
)


def stash_rules(text: str) -> list[str]:
    body = text.split("\nrules:", 1)[1].split("\nhttp:", 1)[0]
    return re.findall(r"^\s*- '([^']+)'\s*$", body, re.M)


def loon_rules(text: str) -> list[str]:
    out = []
    for line in text.splitlines():
        line = line.strip()
        if line.startswith(("DOMAIN,", "DOMAIN-SUFFIX,", "AND,")):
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
    if kind == "DOMAIN-SUFFIX":
        return host == target or host.endswith("." + target)
    raise AssertionError(f"未处理的规则类型 {kind}")


def stash_rewrite_pattern(src: str):
    seg = src.split("  url-rewrite:", 1)[1]
    lines = re.findall(r"^\s*- '([^']+)'\s*$", seg, re.M)
    pats = [re.fullmatch(r"(.+?) - reject-dict", x) for x in lines]
    assert all(pats), f"url-rewrite 只应有 reject-dict: {lines}"
    return pats


def loon_rewrite_pattern(lpx: str) -> str:
    m = re.search(r"^\[Rewrite\]\n(.*?)^\[MitM\]", lpx, re.S | re.M)
    assert m, "找不到 Loon [Rewrite] 段"
    seg = m.group(1)
    lines = [l.strip() for l in seg.splitlines() if l.strip() and not l.strip().startswith("#")]
    assert len(lines) == 1, f"Loon [Rewrite] 应只有 1 条: {lines}"
    pat, action = lines[0].rsplit(" ", 1)
    assert action == "reject-dict", f"Loon 动作为 {action}"
    return pat.replace("\\/", "/")


def main() -> int:
    src = SRC.read_text(encoding="utf-8")
    lpx = PLUGIN.read_text(encoding="utf-8")
    rs = stash_rules(src)

    # 规则：1 条 QUIC + 3 条域名
    assert len(rs) == 4, f"期望 4 条规则，实际 {len(rs)}: {rs}"
    quic = rs[0]
    assert quic == "AND,((DOMAIN,discord.com),(PROTOCOL,QUIC)),REJECT", quic
    dom = rs[1:]
    for r in dom:
        parts = r.split(",")
        assert len(parts) == 4 and parts[2] == "REJECT" and parts[3] == "no-track", f"规则格式不对: {r}"
        assert parts[0] in ("DOMAIN", "DOMAIN-SUFFIX"), f"不支持的规则类型: {r}"

    for h, why in MUST_HIT.items():
        assert any(hit(r, h) for r in dom), f"没覆盖 {why}: {h}"
    for h in MUST_NOT_BLOCK:
        assert not any(hit(r, h) for r in dom), f"误拦业务域: {h}"
    # suffix 规则要罩住其它子域
    for h in ("sub.appsflyer.com", "x.appsflyersdk.com"):
        assert any(hit(r, h) for r in dom), f"suffix 没覆盖 {h}"

    # 重写：Stash 与 Loon 都要命中 Quests/Ads，且不误伤同域正常接口
    s_pats = stash_rewrite_pattern(src)
    l_pat = loon_rewrite_pattern(lpx)
    s_rx = [re.compile(p.group(1)) for p in s_pats]
    l_rx = re.compile(l_pat)
    for u in HIT_URLS:
        assert any(rx.search(u) for rx in s_rx), f"Stash 重写没命中: {u}"
        assert l_rx.search(u), f"Loon 重写没命中: {u}"
    for u in NEGATIVE_URLS:
        assert not any(rx.search(u) for rx in s_rx), f"Stash 重写误伤: {u}"
        assert not l_rx.search(u), f"Loon 重写误伤: {u}"

    # MitM 只该有 discord.com
    mitm = re.findall(r"^\s+- '([^']+)'\s*$", src.split("\n  mitm:", 1)[1].split("\n  url-rewrite:", 1)[0], re.M)
    assert mitm == ["discord.com"], f"Stash mitm 不对: {mitm}"
    l_mitm = re.search(r"hostname\s*=\s*(.+)", lpx)
    assert l_mitm is not None and l_mitm.group(1).strip() == "discord.com", "Loon MitM 不对"

    # 双侧逐条一致（只差 Stash 专有 ,no-track）
    lp = loon_rules(lpx)
    assert len(lp) == len(rs), f"Stash {len(rs)} 条 vs Loon {len(lp)} 条"
    for s, l in zip(rs, lp):
        assert l == s.replace(",no-track", ""), f"不一致: Stash={s} Loon={l}"

    # 不把整域 discord.com 写进 REJECT（会全废）
    assert "DOMAIN,discord.com,REJECT" not in src and "DOMAIN,discord.com,REJECT" not in lpx
    assert "DOMAIN-SUFFIX,discord.com,REJECT" not in src and "DOMAIN-SUFFIX,discord.com,REJECT" not in lpx

    print(f"discord overrides ok ({len(rs)} rules, {len(MUST_HIT)} trackers hit, "
          f"{len(HIT_URLS)} urls rewritten, {len(NEGATIVE_URLS)} biz intact)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
