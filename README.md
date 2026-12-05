# Stash 去广告覆写

自用 Stash 覆写集合。按 App 分文件，互不干扰，纯连接层拦截优先。

## 订阅

| App | 文件 | 覆盖 | 订阅地址 |
|---|---|---|---|
| 番茄小说 | `Stash/DragonRead.stoverride` | 巨量广告网关 | `https://raw.githubusercontent.com/ZJ-zhangcn/Stash-AdBlock/main/Stash/DragonRead.stoverride` |
| 招商银行 | `Stash/CMB.stoverride` | 开屏广告（需 MITM 证书） | `https://raw.githubusercontent.com/ZJ-zhangcn/Stash-AdBlock/main/Stash/CMB.stoverride` |

Stash → 覆写 → 添加 → 粘贴对应 URL。

## 规则出处

每条规则都要能指回证据，写进覆写的 `desc` 或注释里。当前来源：

- **番茄小说**：App 内置 TTNet 配置 `Payload/Reading.app/tnc.json`（明文）。其中声明的广告网关为 `ad.zijieapi.com`、`ads.zijieapi.com`、`ads3-normal{,-hl,-lq,-lf}.zijieapi.com`、`ads5-normal{,-hl,-lq,-lf}.zijieapi.com`，一条正则全覆盖。

  穿山甲 `pangolin-sdk-toutiao.com`、`pglstatp-toutiao.com`、`-ad-sign.*` 等常见域名在本版本（7.4.7.32）的明文资源与二进制明文段中**均搜不到**，故未收录；等抓到实际请求再补。

- **招商银行**：`POST https://webappcfg.paas.cmbchina.com/v1/func/getmarketconfig`，来自真实抓包。开屏配置在 `MarketingPage`（`Enable` / `ImageInfo[]`，素材 ID 形如 `kaiping_*`，路径含 `mbappinitads`）。14.5.0 二进制明文段里能查到 `MarketingPageViewModel`、`SwiftMarketingPageViewController`、`AdType` / `UrlStr` / `JumpUrl` / `TipText` / `imgAdType`，模型未变。

  只关 `MarketingPage`，不动 `FloatWindow`、`FestivalCommon`、`AppInnerCfg`——这个接口同时下发首页浮窗和周节配置，整条拦会误伤。


## 收录原则

- 只写验证过的规则。域名和路径必须有出处（App 内置配置、抓包、二进制字符串），不靠猜。
- 优先连接层 `REJECT`。能用域名拦住的就不启用 MITM，不碰证书。
- 必须改响应体的，用 `http: body-rewrite` 精确到字段，字段不存在时保持原响应不变。
- 不涉及付费内容与账号权益。去广告只去客户端侧的广告请求。

## 新增一个覆写

1. 在 `Stash/` 下建 `<App>.stoverride`，至少包含 `name` / `desc` / `rules`。
2. 跑 `python3 check.py`，确认规则类型、正则、rewrite 动作都合法。
3. 实机装上确认效果，再补进上面的表格。

## 校验

```bash
python3 check.py
```

检查每个覆写的结构、规则类型白名单、`DOMAIN-REGEX` 可编译、`url-rewrite` 动作合法、规则无重复。

## 边界

- 域名随 App 版本变化。升级后广告回归，重新比对 App 内置配置再更新。
- 某个位置出现白屏或无限加载，说明它把「广告加载成功」当必要条件；此时改用 `body-rewrite` 清字段，不要直接 REJECT。
