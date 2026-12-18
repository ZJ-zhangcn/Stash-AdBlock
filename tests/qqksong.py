#!/usr/bin/env python3
"""QQKSong: retain captured ad coverage, add exact GDT CDN hosts, spare business hosts."""
import ipaddress
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STASH = ROOT / "Stash" / "QQKSong.stoverride"
PLUGIN = ROOT / "plugins" / "QQKSong.lpx"
MUST_BLOCK = (
    "ad.tencentmusic.com", "mc.tencentmusic.com", "ssp.tencentmusic.com",
    "adstats.tencentmusic.com", "adtest.tencentmusic.com", "adcdn6.tencentmusic.com",
    "tmead.y.qq.com", "tmeadkg.y.qq.com", "im-x.jd.com",
    "us.l.qq.com", "p.l.qq.com", "monitor.l.qq.com",
    "ii.gdt.qq.com", "xs.gdt.qq.com", "adsmind.gdtimg.com",
    "sdkreport.e.qq.com", "tangram.e.qq.com", "pgdt.gtimg.cn",
    "adsmind.ugdtimg.com", "pgdt.ugdtimg.com", "101.226.142.110",
)
MUST_PASS = (
    "kg.qq.com", "report.kg.qq.com", "httpdns.kg.qq.com", "monitor.kg.qq.com",
    "qkcdn6-media.tencentmusic.com", "kge-resource1.tencentmusic.com",
    "api.tencentmusic.com", "y.qq.com", "y.gtimg.cn", "wa.gtimg.com",
    "rdelivery.qq.com", "publiclog.zhiyan.tencent-cloud.net", "music.ugdtimg.com",
)


def stash_rules(text):
    body = re.split(r"(?m)^http:", text.split("rules:", 1)[1], maxsplit=1)[0]
    return re.findall(r"^\s*- '([^']+)'\s*$", body, re.M)


def loon_rules(text):
    return [line.strip() for line in text.splitlines()
            if re.match(r"^(DOMAIN|DOMAIN-SUFFIX|IP-CIDR),", line.strip())]


def hit(rule, host):
    kind, value, action = rule.split(",", 2)
    if not action.startswith("REJECT"):
        return False
    if kind == "DOMAIN":
        return host == value
    if kind == "DOMAIN-SUFFIX":
        return host == value or host.endswith("." + value)
    if kind == "IP-CIDR":
        try:
            return ipaddress.ip_address(host) in ipaddress.ip_network(value)
        except ValueError:
            return False
    return False


def main():
    stash = stash_rules(STASH.read_text(encoding="utf-8"))
    loon = loon_rules(PLUGIN.read_text(encoding="utf-8"))
    assert len(stash) == len(loon), f"Stash {len(stash)} 条 vs Loon {len(loon)} 条"
    assert all(r.split(",", 2)[1] and r.split(",", 2)[2].startswith("REJECT") for r in stash)
    assert all(r.split(",", 2)[2].split(",", 1)[0] == "REJECT" for r in loon)
    probes = MUST_BLOCK + MUST_PASS
    for host in MUST_BLOCK:
        assert any(hit(r, host) for r in stash), f"Stash 未覆盖广告主机: {host}"
        assert any(hit(r, host) for r in loon), f"Loon 未覆盖广告主机: {host}"
    for host in MUST_PASS:
        assert not any(hit(r, host) for r in stash), f"Stash 误拦业务主机: {host}"
        assert not any(hit(r, host) for r in loon), f"Loon 误拦业务主机: {host}"
    for s, l in zip(stash, loon):
        assert [hit(s, h) for h in probes] == [hit(l, h) for h in probes], \
            f"Stash/Loon 语义不一致: {s} <> {l}"
    print(f"qqksong overrides ok ({len(stash)} rules)")


if __name__ == "__main__":
    main()
