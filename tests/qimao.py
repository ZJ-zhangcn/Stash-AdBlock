#!/usr/bin/env python3
"""七猫小说去广告：自营广告平台 / 各广告联盟域全覆盖、业务域零误伤、双侧一致。

判据：七猫小说 8.13 脱壳 IPA（com.yueyou.cyreader，YYReader.app）静态审计 ——
QMAdSDK 的 a6-remad.qm989.com（/v3/get-splash/index、/v2/splash-report/index、
get-bid-price/index、offline-adv/index）、t-remad.qm989.com（/api/ad/union/sdk/v1/data）、
QXMAdSDK.framework 的 52qumao.com 8 个主机、开屏加载器 load_splash_{csj,gdt,ks,baidu,
jd,luckycat,ms,noah,qumeng,tanx,youku,qm}，以及 CSJAdSDK.bundle / GDTMobSDK / KSAdSDK /
QuMengAdSDK / 主二进制里的各广告联盟主机。全部主机经 AliDNS DoH 实测可解析。
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "Stash" / "Qimao.stoverride"
PLUGIN = ROOT / "plugins" / "Qimao.lpx"

# 必须拦的广告域（每条都在 8.13 包内有出处）
MUST_HIT = {
    # 自营广告平台
    "a6-remad.qm989.com": "QMAdSDK 开屏 / 竞价 / 离线广告",
    "t-remad.qm989.com": "广告上报 /api/ad/union/sdk/v1/data",
    "api-adx.52qumao.com": "QXMAdSDK 广告（52qumao 整域）",
    "ad-drs.52qumao.com": "QXMAdSDK 素材分发",
    # 穿山甲 / GroMore
    "api-access.pangolin-sdk-toutiao.com": "穿山甲取广",
    "api-access.pangolin-sdk-toutiao-b.com": "穿山甲取广备用域",
    "log-api.pangolin-sdk-toutiao.com": "穿山甲上报",
    "sf3-fe-tos.pglstatp-toutiao.com": "CSJAdSDK.bundle 的 ad-pattern 渲染资源",
    "ad.zijieapi.com": "抖音推荐卡广告 dislike 接口",
    # 优量汇
    "mi.gdt.qq.com": "GDT 取广",
    "win.gdt.qq.com": "GDT 竞价",
    "pgdt.gtimg.cn": "GDT 素材 / 配置",
    "pgdt.ugdtimg.com": "GDT 素材 CDN",
    # 快手联盟
    "api.kwaizt.com": "KSAdSDK 取广",
    "api.kuaishouzt.com": "KSAdSDK 取广",
    "ulog-sdk.ksapisrv.com": "KSAdSDK 上报",
    "w1.kskwai.com": "KSAdSDK 素材",
    "static.yximgs.com": "KSAdSDK 素材 CDN",
    # 百青藤 / 百度
    "mobads.baidu.com": "百度 mobads 取广",
    "mobads-logs.baidu.com": "百度 mobads 上报",
    "cpro.baidustatic.com": "百度联盟素材",
    "ada.baidu.com": "百度广告落地 / 检测",
    "union.baidu.com": "百度联盟",
    "wn.pos.baidu.com": "百度网盟点击跟踪",
    "mobads-pre-config.bj.bcebos.com": "百度 SDK 配置 / 开屏素材",
    # 京东联盟 / LuckyCat
    "dsp-x.jd.com": "京东 DSP",
    "xlog.jd.com": "京东联盟上报",
    "janapi.jd.com": "京东联盟 API",
    # 阿里 TanX / UBiX
    "opehs.tanx.com": "TanX 广告",
    "videoproxy.tanx.com": "TanX 视频广告代理",
    "adx-cfg-u1.ubixioe.com": "UBiX 配置",
    "entry-su1.ubixioe.com": "UBiX 入口",
    "md-data-u1.ubixioe.com": "UBiX 数据",
    # 神马 / 汇川 / UC
    "hc-ssp.sm.cn": "汇川 SSP",
    "wolong-dsp.sm.cn": "卧龙 DSP",
    "sdk-log.partner.sm.cn": "神马广告 SDK 上报",
    "huichuan.sm.cn": "汇川广告",
    "pixiu-sdk.uc.cn": "UC 广告渲染模板",
    "image.uczzd.cn": "UC 素材 CDN",
    # 趣盟
    "logrcv.yunxish.com": "QuMeng 日志接收",
    "cpc-service-square.yunxish.com": "QuMeng 竞价服务",
    "cpc-service-square.58iclick.com": "QuMeng 竞价服务",
    "cpc-service-square.iggrowth.cn": "QuMeng 竞价服务",
    "ttl.aiclk.com": "QuMeng 上报",
    "rcv.aiclk.com": "QuMeng 上报",
    # 其他
    "sdk.1rtb.net": "1rtb SDK",
    "sdk-report.1rtb.com": "1rtb 上报",
    "ssp.iytcdn.com": "iytcdn SSP",
    "pre-ssp.iytcdn.com": "iytcdn 预取",
    "a.wearewinner.cn": "wearewinner 广告接口 :34127/api/ads",
    "dsp.ads.umeng.com": "Umeng 广告 DSP",
}

# 绝不能碰：七猫业务 / 分享 / 静态资源域 + 非广告的登录分享 SDK 域
MUST_NOT_BLOCK = (
    "wtzw.com", "xiaoshuo.wtzw.com", "api-cfg.wtzw.com", "api-bc.wtzw.com",
    "api-gw.wtzw.com", "api-ks.wtzw.com", "api-sc.wtzw.com", "api-sp.wtzw.com",
    "api-bs.wtzw.com", "api-nps.wtzw.com", "api-cmnt.wtzw.com", "api-aichat.wtzw.com",
    "cdn.wtzw.com", "cdn-front.wtzw.com", "app-share.wtzw.com", "pictest-cdn.wtzw.com",
    "xiaoshuo.qm989.com", "api-sp.qm989.com", "cdn-audio.qimao.com",
    "www.qimao.com", "openmobile.qq.com", "graph.qq.com", "open.weixin.qq.com",
    "aweme.snssdk.com", "open.douyin.com", "ec5-core.ecombdapi.com", "ecombdapi.com",
    "apps.apple.com", "itunes.apple.com", "www.baidu.com", "m.baidu.com",
    "www.jd.com", "item.jd.com", "passport.jd.com", "www.kuaishou.com",
    "ulogs.umeng.com", "cnlogs.umeng.com", "msg.umengcloud.com", "aspect-upush.umeng.com",
)


def stash_rules(text: str) -> list[str]:
    body = text.split("\nrules:", 1)[1]
    if "\nhttp:" in body:
        body = body.split("\nhttp:", 1)[0]
    return re.findall(r"^\s*- '([^']+)'\s*$", body, re.M)


def loon_rules(text: str) -> list[str]:
    out = []
    for line in text.splitlines():
        line = line.strip()
        if line.startswith(("DOMAIN,", "DOMAIN-SUFFIX,")):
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
    return host == target or host.endswith("." + target)


def main() -> int:
    src = SRC.read_text(encoding="utf-8")
    lpx = PLUGIN.read_text(encoding="utf-8")
    rs = stash_rules(src)

    # 规则：全部 DOMAIN / DOMAIN-SUFFIX REJECT（+ Stash 侧 no-track）
    assert len(rs) == 62, f"期望 62 条规则，实际 {len(rs)}"
    for r in rs:
        parts = r.split(",")
        assert len(parts) == 4, f"规则格式不对: {r}"
        assert parts[0] in ("DOMAIN", "DOMAIN-SUFFIX"), f"规则类型不对: {r}"
        assert parts[2] == "REJECT" and parts[3] == "no-track", f"规则策略不对: {r}"

    for h, why in MUST_HIT.items():
        assert any(hit(r, h) for r in rs), f"没覆盖 {why}: {h}"
    for h in MUST_NOT_BLOCK:
        assert not any(hit(r, h) for r in rs), f"误拦业务域: {h}"

    # 纯域名 REJECT：没有证书、没有重写
    assert "\nhttp:" not in src, "不应有 http: 段"
    assert "[MitM]" not in src and "[Rewrite]" not in src, "Stash 注释别带 Loon 段名"
    assert "[MitM]" not in lpx and "[Rewrite]" not in lpx, "Loon 不应有重写 / 证书段"

    # 双侧逐条一致（只差 Stash 专有 ,no-track）
    lp = loon_rules(lpx)
    assert len(lp) == len(rs), f"Stash {len(rs)} 条 vs Loon {len(lp)} 条"
    for s, l in zip(rs, lp):
        assert l == s.replace(",no-track", ""), f"不一致: Stash={s} Loon={l}"

    print(f"qimao overrides ok ({len(rs)} rules, {len(MUST_HIT)} ad hosts hit, "
          f"{len(MUST_NOT_BLOCK)} biz intact, no cert)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
