# Stash 去广告覆写

自用 Stash 覆写集合。按 App 分文件，互不干扰，纯连接层拦截优先。

## 订阅

| App | 文件 | 覆盖 | 订阅地址 |
|---|---|---|---|
| 番茄小说 | `Stash/DragonRead.stoverride` | 巨量广告网关 | `https://raw.githubusercontent.com/ZJ-zhangcn/Stash-AdBlock/main/Stash/DragonRead.stoverride` |
| 招商银行 | `Stash/CMB.stoverride` | 开屏广告（需 MITM 证书）· 已实机验证 | `https://raw.githubusercontent.com/ZJ-zhangcn/Stash-AdBlock/main/Stash/CMB.stoverride` |
| 美团 | `Stash/Meituan.stoverride` | 外卖/启动/酒店/门票广告位（需 MITM 证书）· 已实机验证 | `https://raw.githubusercontent.com/ZJ-zhangcn/Stash-AdBlock/main/Stash/Meituan.stoverride` |
| 淘宝 | `Stash/Taobao.stoverride` | 广告上报/点击跳转/联盟链接（不支持信息流广告） | `https://raw.githubusercontent.com/ZJ-zhangcn/Stash-AdBlock/main/Stash/Taobao.stoverride` |
| 京东 | `Stash/JD.stoverride` | 开屏广告（需 MITM 证书）· 已实机验证 | `https://raw.githubusercontent.com/ZJ-zhangcn/Stash-AdBlock/main/Stash/JD.stoverride` |
| 盒马 | `Stash/Hema.stoverride` | 开屏视频广告 | `https://raw.githubusercontent.com/ZJ-zhangcn/Stash-AdBlock/main/Stash/Hema.stoverride` |
| 全民K歌 | `Stash/QQKSong.stoverride` | TMEAdSDK 配置/请求 + 优量汇 + 京东 DSP + 腾讯广告监测 · 已实机验证 |
| 哔哩哔哩 | `Stash/Bilibili.stoverride` | 推荐流广告卡 + 开屏广告（**需 MitM**，只做响应改写） | `https://raw.githubusercontent.com/ZJ-zhangcn/Stash-AdBlock/main/Stash/Bilibili.stoverride` |
| 拼多多 | `Stash/PDD.stoverride` | 曝光/点击/AB 埋点（**不能去广告**，见下方说明） | `https://raw.githubusercontent.com/ZJ-zhangcn/Stash-AdBlock/main/Stash/PDD.stoverride` |

Stash → 覆写 → 添加 → 粘贴对应 URL。

## 在线画廊

https://zj-zhangcn.github.io/Stash-AdBlock/ —— 卡片式列表，点 Stash / Loon 直接跳客户端安装，电脑上用复制按钮拿订阅地址。

页面只读 `site/plugins.json`，这份 JSON 由 `gen_site.py` 从 `Stash/*.stoverride` 和 `plugins/*.lpx` 的元数据生成，不在页面里重复维护；`check.py` 会比对，过期直接报错。改完规则提交，GitHub Actions 自动重新生成并部署。

本地预览（`fetch` 不能用 `file://`）：

```bash
python3 gen_site.py && cd site && python3 -m http.server 8000
```

## Loon 插件

同一套规则，另出 `.lpx`，放 `plugins/`。Loon → 插件 → 添加插件 → 粘贴对应 URL。

| App | 文件 | 覆盖 | 需要证书 | 插件地址 |
|---|---|---|---|---|
| 番茄小说 | `plugins/DragonRead.lpx` | 巨量广告网关 | 否 | `https://cdn.jsdelivr.net/gh/ZJ-zhangcn/Stash-AdBlock@main/plugins/DragonRead.lpx` |
| 招商银行 | `plugins/CMB.lpx` | 开屏广告 | 是 | `https://cdn.jsdelivr.net/gh/ZJ-zhangcn/Stash-AdBlock@main/plugins/CMB.lpx` |
| 美团 | `plugins/Meituan.lpx` | 外卖/启动/酒店/门票广告位 | 是 | `https://cdn.jsdelivr.net/gh/ZJ-zhangcn/Stash-AdBlock@main/plugins/Meituan.lpx` |
| 淘宝 | `plugins/Taobao.lpx` | 广告上报/点击跳转/联盟链接 | 否 | `https://cdn.jsdelivr.net/gh/ZJ-zhangcn/Stash-AdBlock@main/plugins/Taobao.lpx` |
| 京东 | `plugins/JD.lpx` | 开屏广告 | 是 | `https://cdn.jsdelivr.net/gh/ZJ-zhangcn/Stash-AdBlock@main/plugins/JD.lpx` |
| 盒马 | `plugins/Hema.lpx` | 开屏视频广告 | 否 | `https://cdn.jsdelivr.net/gh/ZJ-zhangcn/Stash-AdBlock@main/plugins/Hema.lpx` |
| 全民K歌 | `plugins/QQKSong.lpx` | TMEAdSDK + 优量汇 + 京东 DSP + 腾讯广告监测 | 否 | `https://cdn.jsdelivr.net/gh/ZJ-zhangcn/Stash-AdBlock@main/plugins/QQKSong.lpx` |
| 拼多多 | `plugins/PDD.lpx` | 曝光/点击/AB 埋点（**不能去广告**） | 否 | `https://cdn.jsdelivr.net/gh/ZJ-zhangcn/Stash-AdBlock@main/plugins/PDD.lpx` |

订阅地址走 jsDelivr：`raw.githubusercontent.com` 的 CDN 缓存会让推送后几十秒内还是旧内容，Loon 里直接填上面的 URL。

和 Stash 版只差三处，都是客户端语法差异：

- `no-track` 是 Stash 专有参数，Loon 没有，去掉。
- Loon 没有 `DOMAIN-REGEX`，番茄那一条域名正则拆成 10 条 `DOMAIN`。
- 招商的 `response-jq` 换成 `scripts/cmb-getmarketconfig.js`，顺带兼容 URL 编码 JSON。

Loon 里 `URL-REGEX` 和响应脚本都要解密流量，所以需要证书的那几个插件装完还要在 Loon 里开启 MitM 并信任证书。

## 规则出处

每条规则都要能指回证据，写进覆写的 `desc` 或注释里。当前来源：

- **番茄小说**：App 内置 TTNet 配置 `Payload/Reading.app/tnc.json`（明文）。其中声明的广告网关为 `ad.zijieapi.com`、`ads.zijieapi.com`、`ads3-normal{,-hl,-lq,-lf}.zijieapi.com`、`ads5-normal{,-hl,-lq,-lf}.zijieapi.com`，一条正则全覆盖。

  穿山甲 `pangolin-sdk-toutiao.com`、`pglstatp-toutiao.com`、`-ad-sign.*` 等常见域名在本版本（7.4.7.32）的明文资源与二进制明文段中**均搜不到**，故未收录；等抓到实际请求再补。

- **招商银行**：`POST https://webappcfg.paas.cmbchina.com/v1/func/getmarketconfig`，来自真实抓包。开屏配置在 `MarketingPage`（`Enable` / `ImageInfo[]`，素材 ID 形如 `kaiping_*`，路径含 `mbappinitads`）。14.5.0 二进制明文段里能查到 `MarketingPageViewModel`、`SwiftMarketingPageViewController`、`AdType` / `UrlStr` / `JumpUrl` / `TipText` / `imgAdType`，模型未变。

  只关 `MarketingPage`，不动 `FloatWindow`、`FestivalCommon`、`AppInnerCfg`——这个接口同时下发首页浮窗和周节配置，整条拦会误伤。

- **发现精彩（广发）**：真机 mitmproxy 抓包确认。启动后 1 秒内：

  - `POST wap.cgbchina.com.cn/.../getPersonalizedRecommendations.fun` → 7.5 KB JSON
  - 随即下载 `static.95508.com/icppweb/images/modelMaterial/advertising/2026xxxx/....gif`，最大一张 **2.29 MB**

  响应结构：`body.advertisementData.advertiseConfigData` 里 `advertiseCode=GGW2603131555`、`advertiseTitle=APP首页标准版浮窗`、`countDown=3`（界面上就是「3s跳过」）、`popTimes=1`；素材地址在 `advertiseMaterialData[].materialImages[].imageUrl`，前缀由 `body.imgUrlPrefix` 给出。

  规则用真实响应体做过回归：清零后 `countDown=0`、`popTimes=0`、`advertiseStatus="0"`、`advertiseMaterialData=[]`，`header` 与 `body.imgUrlPrefix` 逐字节不变。

  早期结论「MITM 对该 App 不生效」是错的——当时只把 `wap.cgbchina.com.cn` 的响应整体换空，而广告文案由本地下发、图片走 `static.95508.com`，所以看不出差别；真实原因是一直没锁定素材域名。


- **美团**：12.70.401 二进制明文段（67 MB）直接含广告接口路径，全部实测在线：

  - `adapi.waimai.meituan.com/adhub/v1/getAds`、`/api/ad/landingPage`（外卖广告位，整个子域只服务广告）
  - `adhub-cloud.sankuai.com/adhub/v1/getAds`（支付页 banner）
  - `contents.meituan.com/commerce/launch/ad/{getAdDependentInfo,batchGetAdDependentInfo,getDspBlacklist,track}`（**启动广告**依赖信息）
  - `mapi.meituan.com/baymax/mtbizer/mtdealad.bin`（交易页广告位）
  - `apihotel.meituan.com/campaigns/v1/adverts/{batch/details,details}`（酒店频道）
  - `apitrip.meituan.com/freetour/api/ad/common`、`aes/trip/ad/cpc`（门票频道）

  实测响应：`contents.meituan.com` 那条返回 `{"code":400,"message":"操作系统类型不能为空,APP版本不能为空"}`，是接口自身的参数校验，证明路由真实存在；酒店/门票返回 `Forbidden,Contact:it.mtgsig@meituan.com`（网关签名校验）；外卖广告返回 403。

  包内**没有**任何第三方广告 SDK（穿山甲、优量汇、Mintegral、AppLovin 全部零命中），美团广告是自建体系，所以只能按接口路径拦，不能按广告联盟域名拦。广告素材 CDN（`p0/p1/s3plus.meituan.net`）不动，避免误伤商品图与图标。

- **发现精彩（广发）开屏**：实测无法用网络侧规则去掉，已移除。验证过程：飞行模式冷启动仍有开屏；卸载重装后首次启动仍有；WiFi 代理指向 mitmproxy 并在 addon 里对 `static.95508.com/icppweb/images/modelMaterial/advertising/` 直接返 403、同时把 `getPersonalizedRecommendations.fun` 的 `advertiseStatus`/`countDown`/`popTimes` 清零并清空素材列表，开屏照常出现。整个启动过程中没有任何素材下载请求。包内搜「运动随心」「意外无忧」零命中，但 `Assets.car` 里有「跳过」文案——原生 UI 壳 + 素材另走一条不经系统代理的通道（QUIC 或自建栈）。`rvictl` 在 macOS 27 已移除，无法做全量抓包确认。结论：只能改包，成本高于收益。

- **淘宝**：抓包 + 包内字符串。淘宝 10.69.16 冷启动 5 次均无开屏广告（无现象可处理），信息流广告接口抓不到——主 API 走自建网络栈，WiFi 代理只收到日志上报类请求，滑动首页后新增请求全部是 `loggw-ex.alipay.com` / `sjarvis.taobao.com` 这类埋点。

  能确认并拦截的只有三组：

  - `h-adashx.ut.taobao.com/upload`：阿里妈妈曝光/点击上报，单次冷启动 24 个 POST
  - `click.mz.simba.taobao.com`：广告点击跳转，IPA 内 9 处硬编码
  - `ulk.alimama.com` / `tfc.alimama.com`：阿里妈妈联盟链接，IPA 内 applinks 声明

  广告 SDK 是阿里妈妈 `Munion`（`MunionAdRequestMiddleware`、`MunionCPCManager`、`MGAMunionMonitor*`），开屏模块是 `BootImage`（`BootImageConfigCenter`、`MMADBootImageModel`、`MMBootImageHelper`），模板在 `DinamicXPreset_TBBootImage/`。素材地址全部由配置下发，二进制里没有任何广告 URL，所以不做无凭据的猜测。

- **京东**：真机 mitmproxy 抓包确认。开屏素材是唯一一张全屏竖图，启动第 4 秒加载：

  ```
  m.360buyimg.com/mobilecms/s1125x2436_jfs/.../02584659845c06fb.jpg.avif
  ```

  同一次启动的首页信息流全部是 `s714x714` / `s744x744` 方图，横幅是 `s1242x130`，`s1125x2436` 整个抓包里只出现 1 次。清掉 App 缓存后再次冷启动，素材被 403 就再没出现过——说明开屏素材是下载缓存的，不是内置的。

  规则按「高度 ≥ 1300 的 mobilecms 竖图」拦，覆盖 1334 / 1624 / 2436 / 2556 / 2622 / 2778 等机型裁图。7 个样本（含真实抓包 URL 与假想机型）回归通过，方图、横幅、图标全部不命中。

  同一批抓包里的 `vod.300hu.com` 视频经实测与本规则无关：只拦那一类视频并没有影响开屏，所以不拦，避免误伤首页视频模块。

- **盒马**：真机 mitmproxy 抓包确认。开屏是淘宝视频广告，启动第 1 秒就取流：

  ```
  cloud.video.taobao.com/play/u/263685747/p/2/e/6/t/1/521731888231.mp4?appKey=38829
    → 302 → video-zb.cloudvideocdn.taobao.com/.../20250603_..._521731888231_...mp4   (2,883,217 字节)
  ```

  `appKey=38829` 是盒马的 appKey。抓包里竖屏大图只有首页素材，没有开屏图片，说明开屏只走视频这一路。拦掉取流跳转与 CDN 后冷启动实测开屏消失，首页商品/直播未受影响。

  用纯域名规则（`REJECT`），不需要证书。

- **全民K歌**：11.5.38（`com.tencent.QQKSong`，ID 910513149，IPA 下载自 App Store，未脱壳）静态分析。主二进制是 FairPlay 加密的（`cryptid 1`），但广告配置 JSON 落在明文段，可直接读出：

  ```json
  {"pid":"2005673044075199192","adDomain":"https://ssp.tencentmusic.com/xaccess",
   "adPreloadDomain":"https://ssp.tencentmusic.com/preload","requestAd":false,
   "getAdFailTracking":"https://ssp.tencentmusic.com/getAdFail/single?posId=4712697059720676912"}
  {"pid":"2619222522539629399","adDomain":"https://ssp.tencentmusic.com/adx","requestAd":true}
  {"name":"PANGLE","mediumId":"5147861","placementId":"945881624","enable":true}
  ```

  SDK 侧还硬编码 `https://tmead.y.qq.com/mareportsimp/ReportSimpleBatch`、`tmeadkg.y.qq.com/maproxy`、`https://adstats.tencentmusic.com`、`com.tencentmusic.ad.ios`；包内有 `TMEAdSDK.bundle`（开屏摇一摇/滑动交互图）和 `splash_shake.json` / `splash_swipe.json`。

  优量汇部分来自 `[AMSBase]TGGDT*` 类名字符串与 `https://t.gdt.qq.com/conv/src/6/conv`、`ttc.gdt.qq.com/{picasso/preload/template_list,style_factory,dot_ad/*,push_ad/*}`、`xs.gdt.qq.com/...`、`https://adsmind.gdtimg.com/ads`。

  第二次抓包（重装后，520 个请求）补齐三处并行通道：`mc.tencentmusic.com/sdk/config` 与 `ad.tencentmusic.com/sdk/config` 是**同一接口的两个源**（版本号、token 完全一致），只拦一个另一个照常下发；`im-x.jd.com/dsp/np?v=707` 是京东 DSP 竞价，开屏京东广告从这儿进；`us.l.qq.com/exapp?adposcount=1`、`p.l.qq.com/p?oid=…`、`monitor.l.qq.com/ping` 是腾讯广告位与曝光监测。

  所以按域名拦：`ssp.tencentmusic.com`（广告请求主通道）、`adstats` / `adtest.tencentmusic.com`（失败上报与测试环境）、`tmead` / `tmeadkg.y.qq.com`（曝光上报）、`*.gdt.qq.com`（优量汇请求与模板）、`*.gdtimg.com`（广告素材）。不做 `tencentmusic.com` 通配——`kge-resource1.tencentmusic.com` 是音效贴纸 CDN；`kg.qq.com` / `monitor.kg.qq.com` / `gdc.kg.qq.com` 是主业务与监控，不动；`ads.privacy.qq.com` 是用户自己点「广告隐私设置」才访问的，也不拦。

  真机 mitmproxy 抓包（Stash 关闭，还原原始流量）拿到完整链路，与静态分析一致并补出三个漏网域名：

  ```
  GET  ad.tencentmusic.com/config/uni?pid=400&memberLevel=1…        广告位配置      23 次/冷启动
  GET  ad.tencentmusic.com/sdk/ad/strategies?mediumId=1726552…      广告策略
  GET  ad.tencentmusic.com/sdk/config?version=v_20261124165827…     SDK 配置
  POST tmeadkg.y.qq.com/maproxy/getPbCompressAd                   广告请求 → protobuf（11 KB）
       └─ 创意：adcdn6.tencentmusic.com/beta/test/*.jpg
                 qkcdn6-media.tencentmusic.com/beta/videov2/*.mp4
       └─ 点击：qmkege://kege.com?action=webview&url=…（c.y.qq.com/r/…）
       └─ 上报：tmead.y.qq.com/mareport/report + mareportsimp/ReportSimpleBatch（256 次）
  POST xs.gdt.qq.com/style_factory/{module_list,template_list}      优量汇动态模板
  POST sdkreport.e.qq.com/link_event（55 次）/ tangram.e.qq.com/updateSetting（17 次）
  GET  pgdt.gtimg.cn/141/20204/snscosdownload/SZ/reserved/…（79 次）  优量汇素材
  GET  adsmind.gdtimg.com/ads_svp_video__*.f140112.mp4（60 次）      优量汇视频素材
  GET  httpdns.kg.qq.com/api/v2/d?host=ad.tencentmusic.com          HTTPDNS 解析
  GET  https://101.226.142.110/sdk/config?version=…（7 次）          裸 IP 直连同一广告配置
  ```

  关键教训：`ad.tencentmusic.com` 是真正的 SDK 配置入口，静态字符串里没出现在前列；而且 HTTPDNS 会把广告域名解析成 `101.226.142.110` 后**裸 IP 直连**，`/sdk/config` 走的是 IP 形式 URL，`DOMAIN` 规则匹配不到——必须配 `IP-CIDR,101.226.142.110/32,REJECT,no-resolve`。

  回归脚本把抓包里 50 个 host 回放到规则上：11 个命中拦截、业务域名全部放行（`kg.qq.com` 系、`qkcdn6-media`、`kge-resource1`、`api.tencentmusic.com`）。

  验证陷阱：改完规则必须先**清 App 缓存或重装**再测。开屏素材是下载到本地的（`adcdn6` 图 + `qkcdn6` 视频），只拦请求不删缓存，旧素材照播，会误判成「规则没生效」。实测 v1.0.2 + 重装后开屏广告消失。

  不拦的：`qkcdn6-media.tencentmusic.com`（作品/开屏视频共用 CDN，开屏视频素材靠切断 `getPbCompressAd` 而不下发）、`kge-resource1.tencentmusic.com`（音效贴纸）、`imgnew.ddimg.mobi`（金币商城商品图，非广告）、`otheve.beacon.qq.com`（灯塔埋点，与广告无关）。

- **拼多多**：8.34.0（`com.xunmeng.pinduoduo`，ID 1044283059）**网络层去广告不可行**，结论来自实测而非猜测：

  - 主二进制 FairPlay 加密且做了字符串加固，全包只扒出 7 个业务域名（`apiv4.yangkeduo.com`、`t21img.yangkeduo.com`、`ws.yangkeduo.com` 等），`GDTMob`/`BUAdSDK`/`Pangle`/`Mintegral`/`AppLovin` 全部零命中——拼多多广告是自研的，没有第三方广告 SDK 域名可拦。
  - 真机 mitmproxy 抓包（冷启动 + 刷两屏信息流，480 条请求）只抓到埋点：`th-b.pinduoduo.com/t.gif`（曝光/点击）、`ta.pinduoduo.com/t.gif`（商品曝光）、`abtk.pinduoduo.com/t.gif`（AB 触发）、`ac.pinduoduo.com/ac.gif`、`apm-a.pinduoduo.com`、`xg.pinduoduo.com`（风控指纹）。
  - 业务与广告流量完全不经过系统代理：App 用自己的 HTTPDNS（`GET http://<ip>/v3/d?type=addrs&dn=<长 hex>`，域名被加密成不可逆哈希）解析后走自有网络栈直连，`api.pinduoduo.com`、商品图、开屏素材一条都没出现。
  - 因此本覆写只拦埋点，`desc` 里写明不能去广告。真要去广告只能改包注入（重签名 + 风控对抗），成本与账号风险都高，不做。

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
3. 在 `plugins/` 下建同名 `<App>.lpx`：规则照搬，去掉 `no-track`，`DOMAIN-REGEX` 拆成 `DOMAIN`，`response-jq` 写成 `scripts/*.js` 并用 `script-path` 引用。
4. 跑 `python3 check.py`，确认元数据齐全、图标文件存在、规则类型和正则合法、jq 能编译、Loon 规则类型和 MitM 覆盖对得上、脚本能跑通。
5. 实机装上确认效果，再补进上面的两个表格。

## 校验

```bash
python3 check.py
```

检查每个覆写的：元数据九项是否齐全、`icon` 指向的文件是否真在 `icons/`、规则类型是否在 Stash 白名单、`DOMAIN-REGEX` / `URL-REGEX` 能否编译、`url-rewrite` 动作是否合法、`response-jq` 能否被真实 `jq` 编译、规则是否重复。

插件另外查：`#!` 必填项、有没有混进 Stash 专有的 `no-track` / `#!openUrl`、Loon 规则类型白名单、`URL-REGEX` 与响应脚本的域名是否都在 `[MitM]` 里、`script-path` 指向的本地脚本是否存在，并跑一遍 `scripts/test_*.js`（回放真实响应体）。还要求每个覆写都有同名插件。

## 边界

- 域名随 App 版本变化。升级后广告回归，重新比对 App 内置配置再更新。
- 某个位置出现白屏或无限加载，说明它把「广告加载成功」当必要条件；此时改用 `body-rewrite` 清字段，不要直接 REJECT。
