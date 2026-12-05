#!/usr/bin/env python3
"""Validate the DragonRead Stash override: structure, rule types, ad-host coverage.

Stdlib only — Stash itself is the authority on full YAML; this checks the parts
that silently break a rule (unknown type, bad regex, uncovered host).
"""
import re
import sys
from pathlib import Path

OVERRIDE = Path(__file__).parent / "Stash" / "DragonRead.stoverride"

# https://stash.wiki/en/rules/rule-types
RULE_TYPES = {
    "DOMAIN", "DOMAIN-SUFFIX", "DOMAIN-KEYWORD", "DOMAIN-WILDCARD", "DOMAIN-REGEX",
    "GEOIP", "IP-ASN", "IP-CIDR", "IP-CIDR6", "NETWORK", "PROTOCOL", "DST-PORT",
    "SRC-IP", "SRC-PORT", "RULE-SET", "GEOSITE", "PROCESS-NAME", "PROCESS-PATH",
    "SCRIPT", "AND", "OR", "NOT", "USER-AGENT", "URL-REGEX", "MATCH",
}

# Every ad gateway variant confirmed present in the app's tnc.json.
AD_HOSTS = [
    "ad.zijieapi.com",
    "ads.zijieapi.com",
    "ads3-normal.zijieapi.com",
    "ads3-normal-hl.zijieapi.com",
    "ads3-normal-lq.zijieapi.com",
    "ads3-normal-lf.zijieapi.com",
    "ads5-normal.zijieapi.com",
    "ads5-normal-hl.zijieapi.com",
    "ads5-normal-lq.zijieapi.com",
    "ads5-normal-lf.zijieapi.com",
]

# Hosts the regex must NOT catch — blocking these breaks the app.
KEEP_HOSTS = [
    "api.fqnovel.com",
    "api5-normal-lf.fqnovel.com",
    "saveu5-normal.zijieapi.com",
    "log.zijieapi.com",
]

RULE_LINE = re.compile(r"^\s*-\s*'(?P<rule>[^']+)'\s*$")


def load_rules(path: Path) -> list[str]:
    """Pull the `rules:` list out of the override, asserting it is the only block."""
    rules, in_rules = [], False
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.rstrip() == "rules:":
            in_rules = True
            continue
        if in_rules:
            m = RULE_LINE.match(line)
            if m:
                rules.append(m.group("rule"))
            elif line.strip() and not line.lstrip().startswith("#"):
                break  # left the rules block
    assert rules, "no rules parsed — override structure changed"
    return rules


def main() -> int:
    rules = load_rules(OVERRIDE)

    unknown = [r for r in rules if r.split(",")[0] not in RULE_TYPES]
    assert not unknown, f"unsupported rule types: {unknown}"

    malformed = [r for r in rules if len(r.split(",")) < 3]
    assert not malformed, f"rules missing a policy: {malformed}"

    regexes = [re.compile(r.split(",")[1]) for r in rules if r.startswith("DOMAIN-REGEX,")]
    assert regexes, "no DOMAIN-REGEX rule found"

    missing = [h for h in AD_HOSTS if not any(rx.match(h) for rx in regexes)]
    assert not missing, f"ad hosts not covered: {missing}"

    over = [h for h in KEEP_HOSTS if any(rx.match(h) for rx in regexes)]
    assert not over, f"regex over-matches app hosts: {over}"

    print(f"ok: {len(rules)} rules, {len(AD_HOSTS)} ad hosts covered, {len(KEEP_HOSTS)} kept")
    return 0


if __name__ == "__main__":
    sys.exit(main())
