# 番茄小说 去广告（Stash）

番茄小说 iOS 去广告覆写。纯连接层 `REJECT`，不启用 MITM，不依赖证书。

## 订阅

```
https://raw.githubusercontent.com/ZJ-zhangcn/DragonRead-AdBlock/main/Stash/DragonRead.stoverride
```

Stash → 覆写 → 添加 → 粘贴上面的 URL。

## 拦的是什么

广告域名清单来自 App 内置的 TTNet 配置 `tnc.json`（明文），不是猜的：

- 广告网关：`ad.zijieapi.com`、`ads.zijieapi.com`、`ads3-normal{,-hl,-lq,-lf}.zijieapi.com`、`ads5-normal{,-hl,-lq,-lf}.zijieapi.com`
- 广告 SDK：穿山甲 `pangolin-sdk-toutiao.com`、`pglstatp-toutiao.com`、`pangle.io`
- 埋点上报：`*-applog.fqnovel.com`、`*-misc.fqnovel.com`、`toutiaocloud.*`
- 直播引流：`webcast-*.douyin*.com`、`*-webcast-sign.douyinpic.com`

## 边界

- 只去掉客户端侧的广告请求。VIP 章节、付费内容属于服务端账号权益，本覆写不涉及。
- 若某个位置出现白屏或无限加载，说明该位置把「广告加载成功」当作必要条件；此时需要抓包定位后改用 `http: body-rewrite` 清 JSON 字段，而不是直接 REJECT。
- 域名会随版本变化。升级 App 后若广告回归，用 `strings`/`tnc.json` 重新比对。

## 校验

```bash
python3 check.py
```

检查 YAML 可解析、规则类型在 Stash 白名单内、`DOMAIN-REGEX` 能编译并覆盖全部广告网关变体。
