# Stash 去广告覆写

自用 Stash 覆写集合。按 App 分文件，互不干扰，纯连接层拦截优先。

## 订阅

| App | 文件 | 覆盖 | 订阅地址 |
|---|---|---|---|
| 番茄小说 | `Stash/DragonRead.stoverride` | 巨量广告网关 | `https://raw.githubusercontent.com/ZJ-zhangcn/Stash-AdBlock/main/Stash/DragonRead.stoverride` |
| 招商银行 | `Stash/CMB.stoverride` | 开屏广告（需 MITM 证书） | `https://raw.githubusercontent.com/ZJ-zhangcn/Stash-AdBlock/main/Stash/CMB.stoverride` |
| 美团 | `Stash/Meituan.stoverride` | 外卖/启动/酒店/门票广告位（需 MITM 证书）· 已实机验证 | `https://raw.githubusercontent.com/ZJ-zhangcn/Stash-AdBlock/main/Stash/Meituan.stoverride` |

Stash → 覆写 → 添加 → 粘贴对应 URL。

## 规则出处

每条规则都要能指回证据，写进覆写的 `desc` 或注释里。当前来源：

- **番茄小说**：App 内置 TTNet 配置 `Payload/Reading.app/tnc.json`（明文）。其中声明的广告网关为 `ad.zijieapi.com`、`ads.zijieapi.com`、`ads3-normal{,-hl,-lq,-lf}.zijieapi.com`、`ads5-normal{,-hl,-lq,-lf}.zijieapi.com`，一条正则全覆盖。

  穿山甲 `pangolin-sdk-toutiao.com`、`pglstatp-toutiao.com`、`-ad-sign.*` 等常见域名在本版本（7.4.7.32）的明文资源与二进制明文段中**均搜不到**，故未收录；等抓到实际请求再补。

- **招商银行**：`POST https://webappcfg.paas.cmbchina.com/v1/func/getmarketconfig`，来自真实抓包。开屏配置在 `MarketingPage`（`Enable` / `ImageInfo[]`，素材 ID 形如 `kaiping_*`，路径含 `mbappinitads`）。14.5.0 二进制明文段里能查到 `MarketingPageViewModel`、`SwiftMarketingPageViewController`、`AdType` / `UrlStr` / `JumpUrl` / `TipText` / `imgAdType`，模型未变。

  只关 `MarketingPage`，不动 `FloatWindow`、`FestivalCommon`、`AppInnerCfg`——这个接口同时下发首页浮窗和周节配置，整条拦会误伤。

- **发现精彩（广发）**：`POST https://wap.cgbchina.com.cn/mdpNativeApi/.../getPersonalizedRecommendations.fun`，来自真实抓包。请求体 `advertiseCode=GGW2603131555`，响应 `body.advertisementData` 含 `advertiseStatus`、`advertiseConfigData.{countDown,popTimes}`、`advertiseMaterialData[]`，标题「APP首页标准版浮窗」。

  该接口在 9.20.0 上实测仍存活（空 body 返回本应用的 `rtp_get_request_json_error` 信封，说明路由未变）。9.20.0 二进制明文段和包内资源里这些串全部搜不到——业务逻辑已远程化到 mPaaS/H5，所以证据只能来自抓包而不是静态分析。

  **没收录的**：`8.95508.com/creditbank/mgs/mgw.htm` 网关（`operation-type: alipay.client.getUnionResource`）。响应是加密 protobuf，无法按字段改写；整条拦会连带打挂启动资源。之前实测拦了它也仍有 3 秒启动等待——那个等待是客户端本地延时，不是网络广告，网络侧拦不掉。


- **美团**：12.70.401 二进制明文段（67 MB）直接含广告接口路径，全部实测在线：

  - `adapi.waimai.meituan.com/adhub/v1/getAds`、`/api/ad/landingPage`（外卖广告位，整个子域只服务广告）
  - `adhub-cloud.sankuai.com/adhub/v1/getAds`（支付页 banner）
  - `contents.meituan.com/commerce/launch/ad/{getAdDependentInfo,batchGetAdDependentInfo,getDspBlacklist,track}`（**启动广告**依赖信息）
  - `mapi.meituan.com/baymax/mtbizer/mtdealad.bin`（交易页广告位）
  - `apihotel.meituan.com/campaigns/v1/adverts/{batch/details,details}`（酒店频道）
  - `apitrip.meituan.com/freetour/api/ad/common`、`aes/trip/ad/cpc`（门票频道）

  实测响应：`contents.meituan.com` 那条返回 `{"code":400,"message":"操作系统类型不能为空,APP版本不能为空"}`，是接口自身的参数校验，证明路由真实存在；酒店/门票返回 `Forbidden,Contact:it.mtgsig@meituan.com`（网关签名校验）；外卖广告返回 403。

  包内**没有**任何第三方广告 SDK（穿山甲、优量汇、Mintegral、AppLovin 全部零命中），美团广告是自建体系，所以只能按接口路径拦，不能按广告联盟域名拦。广告素材 CDN（`p0/p1/s3plus.meituan.net`）不动，避免误伤商品图与图标。

## 已排除
- **发现精彩（广发，`com.cgb.creditcard.iphone` 9.20.0）**：MITM 对该 App 不生效。把 `wap.cgbchina.com.cn` 全部响应替换为空 JSON，App 行为无任何变化；同时脚本探针零输出、`getUnionResource` 请求回 204 后开屏广告照常出现。即证书固定或流量未进 Stash，网络侧改写这条路走不通，已从仓库移除。

## 收录原则

- 只写验证过的规则。域名和路径必须有出处（App 内置配置、抓包、二进制字符串），不靠猜。
- 优先连接层 `REJECT`。能用域名拦住的就不启用 MITM，不碰证书。
- 必须改响应体的，用 `http: body-rewrite` 精确到字段，字段不存在时保持原响应不变。
- 不涉及付费内容与账号权益。去广告只去客户端侧的广告请求。

## 新增一个覆写

1. 在 `Stash/` 下建 `<App>.stoverride`，元数据九项填全：

   ```yaml
   name: '应用名 去广告'
   desc: '一句话说清拦什么、不碰什么。'
   author: 'ZJ-zhangcn'
   homepage: 'https://github.com/ZJ-zhangcn/Stash-AdBlock'
   icon: 'https://raw.githubusercontent.com/ZJ-zhangcn/Stash-AdBlock/main/icons/<App>.jpg'
   openUrl: 'https://apps.apple.com/app/id<应用ID>'
   category: '去广告'
   date: 'YYYY-MM-DD'
   version: '1.0.0'
   ```

2. 图标自托管：512×512 的 `<App>.jpg` 放 `icons/`，不要外链别人的图床。用 `https://itunes.apple.com/lookup?id=<应用ID>&country=cn` 拿 `artworkUrl512`，改成 `/512x512bb.jpg` 下载。
3. 跑 `python3 check.py`，确认元数据齐全、图标文件存在、规则类型和正则合法、jq 能编译。
4. 实机装上确认效果，再补进上面的表格。

## 校验

```bash
python3 check.py
```

检查每个覆写的：元数据九项是否齐全、`icon` 指向的文件是否真在 `icons/`、规则类型是否在 Stash 白名单、`DOMAIN-REGEX` / `URL-REGEX` 能否编译、`url-rewrite` 动作是否合法、`response-jq` 能否被真实 `jq` 编译、规则是否重复。

## 边界

- 域名随 App 版本变化。升级后广告回归，重新比对 App 内置配置再更新。
- 某个位置出现白屏或无限加载，说明它把「广告加载成功」当必要条件；此时改用 `body-rewrite` 清字段，不要直接 REJECT。
