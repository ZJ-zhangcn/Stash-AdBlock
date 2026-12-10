#!/usr/bin/env python3
"""中国电信：只拦 IPA 明确配置的欢乐游戏外链；业务域与共享 CDN 不误伤。"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "Stash" / "ChinaTelecom.stoverride"


def rules(text):
    body = text.split("\nrules:", 1)[1]
    return re.findall(r"^\s*- '([^']+)'\s*$", body, re.M)


def hit(rule, host):
    kind, target, policy, *_ = rule.split(",")
    if kind == "DOMAIN":
        return host == target
    if kind == "DOMAIN-SUFFIX":
        return host == target or host.endswith("." + target)
    if kind == "IP-CIDR":
        import ipaddress
        try:
            return ipaddress.ip_address(host) in ipaddress.ip_network(target)
        except ValueError:
            return False
    raise AssertionError(f"unsupported rule: {rule}")


def main():
    text = SRC.read_text(encoding="utf-8")
    rs = rules(text)
    assert len(rs) == 3, rs
    assert any(hit(r, "y.buslive.cn") for r in rs)
    assert not any(hit(r, "2fy.buslive.cn") for r in rs), "不能扩大到 buslive.cn 子域"
    for ip in ("122.229.8.47", "122.229.29.89"):
        assert any(hit(r, ip) for r in rs), f"漏了上游交叉 IP: {ip}"
    for host in ("www.189.cn", "shouji.189.cn", "cservice.client.189.cn",
                 "offlinedata.alicdn.com", "h.trace.qq.com"):
        assert not any(hit(r, host) for r in rs), f"误拦业务/共享域: {host}"
    print("chinatelecom override ok (1 IPA rule + 2 upstream IP rules)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
