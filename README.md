# Stash-AdBlock

按 App 拆分的去广告覆写集合。Stash 和 Loon 各一份，规则同源、分文件维护，能用连接层 `REJECT` 解决的就不上证书。

在线画廊：**https://zj-zhangcn.github.io/Stash-AdBlock/**

## 安装

地址同源，只有文件名不同，粘进客户端时把 `<id>` 换成表里的文件名：

- Stash：`https://zj-zhangcn.github.io/Stash-AdBlock/Stash/<id>.stoverride`
- Loon：`https://zj-zhangcn.github.io/Stash-AdBlock/plugins/<id>.lpx`

Stash → 覆写 → 添加 → 粘贴 URL；Loon → 插件 → 添加插件 → 粘贴 URL。标「需证书」的装完还要在客户端开启 MitM 并信任证书。

| App | 文件 | 拦什么 | 证书 | 版本 |
|---|---|---|---|---|
| 哔哩哔哩 | `Bilibili` | 推荐流广告卡、开屏、竖屏 story 广告项、底栏五个可关的 tab | 是 | 1.5.1 |
| 招商银行 | `CMB` | 开屏 `MarketingPage` | 是 | 1.0.0 |
| 得力e+ | `Deli` | TopOn/GDT/灵叶/穿山甲/快手联盟等六家广告 SDK 域名 | 否 | 1.0.0 |
| 番茄小说 | `DragonRead` | 巨量广告网关、小游戏广告位、广告图片签名、章末广告视频 | 是 | 1.1.0 |
| 盒马 | `Hema` | 开屏视频取流与 CDN | 否 | 1.0.0 |
| 京东 | `JD` | 开屏竖图素材 | 是 | 1.0.0 |
| 美团 | `Meituan` | 外卖/启动/酒店/门票广告接口 | 是 | 1.0.0 |
| 拼多多 | `PDD` | 只拦曝光/点击埋点，**去不了广告** | 否 | 1.0.0 |
| 全民K歌 | `QQKSong` | TMEAdSDK 配置与请求、优量汇、京东 DSP、腾讯广告监测、HTTPDNS 裸 IP | 否 | 1.0.2 |
| 什么值得买 | `SMZDM` | 首页/好价/百科广告卡、开屏、悬浮推广 | 是 | 1.0.0 |
| 淘宝 | `Taobao` | 阿里妈妈曝光上报、广告点击跳转、联盟链接 | 否 | 1.0.0 |
| Top Widgets⁺ | `TopWidgets` | 七家广告 SDK 域名（TopOn/GDT/穿山甲/AppLovin/Mintegral/Unity/百青藤） | 否 | 1.0.0 |
| 闲鱼 | `Xianyu` | 开屏、首页信息流与轮播广告卡、关注流推广、搜索竞价位、顶部 Tab 运营配图 | 是 | 1.1.0 |

## 仓库结构

```
Stash/<id>.stoverride   Stash 覆写，元数据九项 + rules / http
plugins/<id>.lpx        Loon 插件，同规则换语法
icons/<id>.jpg          自托管图标，180×180
tests/<id>.py           逐条断言：规则结构、不误拦、jq 行为、双侧一致性
site/                   在线画廊，只读 site/plugins.json
gen_site.py             从覆写/插件头部生成 plugins.json
check.py                全仓校验
```

`site/plugins.json` 不手写，由 `gen_site.py` 生成，`check.py` 比对防漂移。改完规则提交，Actions 自动重新生成并部署。

本地预览（`fetch` 不能用 `file://`）：

```bash
python3 gen_site.py && cd site && python3 -m http.server 8000
```

## 规则出处

每条规则都要能指回证据，写进覆写的 `desc` 或注释里。证据分三层标注：**本机实测**（IPA 解包 / 抓包）、**上游规则**（第三方名单交叉确认）、**未实测**（按推断写，注明失效表现）。

- **哔哩哔哩**：5.8.x 抓包 + 二进制字符串。推荐流 `feed/index` 按 `card_type` 剔广告卡；开屏走 `app.bilibili.com` 的 `splash`；竖屏 `feed/index/story` 只能过滤广告项，清空会黑屏（v1.3.1 的教训）。底栏 5 个 tab 拆成 5 条独立 rewrite，各带开关，全关时零条命中。

- **招商银行**：`POST https://webappcfg.paas.cmbchina.com/v1/func/getmarketconfig`，来自真实抓包。开屏配置在 `MarketingPage`（`Enable` / `ImageInfo[]`，素材 ID 形如 `kaiping_*`，路径含 `mbappinitads`）。14.5.0 二进制明文段里能查到 `MarketingPageViewModel`、`SwiftMarketingPageViewController`、`AdType` / `UrlStr` / `JumpUrl` / `TipText` / `imgAdType`，模型未变。只关 `MarketingPage`，不动 `FloatWindow`、`FestivalCommon`、`AppInnerCfg`——这个接口同时下发首页浮窗和周节配置，整条拦会误伤。

- **得力e+**：3.6.0 解包，`Frameworks/` 里打包了 AnyThinkSDK（TopOn）、SmartdigimktSDK、GDTMobSDK、LYJTAdSDK、XiaoWaSdkPacket，另有 6 个广告素材 bundle（`CJMobileAd`/`MSAdSDK`/`LY_AdSDK`/`OctAdSDK`/`OctCore`/`LingYeAdSDK`），内容全是开屏摇一摇、上滑、关闭按钮这套素材。主二进制与全部 SDK 框架 `cryptid=1`，拿不到接口路径，所以只有域名层规则、没有 body-rewrite。域名与 SDK 的对应关系取自 Loyalsoldier/clash-rules 与 blackmatrix7 `Advertising.list` 两份名单交叉确认，每个域名都用 AliDNS 实测可解析。不碰 `app.delicloud.com` / `checkin2-app.delicloud.com`（考勤审批主干），`*.gtimg.cn` 只列 `pgdt.gtimg.cn` 一条子域。

- **番茄小说**：App 内置 TTNet 配置 `Payload/Reading.app/tnc.json`（明文）。声明的广告网关为 `ad.zijieapi.com`、`ads.zijieapi.com`、`ads3-normal{,-hl,-lq,-lf}.zijieapi.com`、`ads5-normal{,-hl,-lq,-lf}.zijieapi.com`，一条正则全覆盖。穿山甲 `pangolin-sdk-toutiao.com`、`pglstatp-toutiao.com`、`-ad-sign.*` 在 7.4.7.32 的明文资源与二进制明文段中均搜不到，故未收录。穿山甲接口用 `reject-dict` 返回 `{}` 而不是断连——断连会让 SDK 换线重试，返回空它才认为没有广告。

- **盒马**：真机抓包。开屏是淘宝视频广告，启动第 1 秒取流：`cloud.video.taobao.com/play/u/263685747/p/2/e/6/t/1/521731888231.mp4?appKey=38829` → 302 → `video-zb.cloudvideocdn.taobao.com/...`（2,883,217 字节）。`appKey=38829` 是盒马的 appKey。抓包里竖屏大图只有首页素材，开屏只走视频这一路。拦掉取流跳转与 CDN 后冷启动实测开屏消失，首页商品/直播未受影响。

- **京东**：真机抓包。开屏素材是唯一一张全屏竖图 `m.360buyimg.com/mobilecms/s1125x2436_jfs/...avif`，启动第 4 秒加载。同一次启动首页信息流全是 `s714x714` / `s744x744` 方图，横幅 `s1242x130`，`s1125x2436` 整个抓包里只出现 1 次。清缓存后素材被 403 再没出现过，说明是下载缓存而非内置。规则按「高度 ≥ 1300 的 mobilecms 竖图」拦，覆盖 1334/1624/2436/2556/2622/2778。同批抓包里的 `vod.300hu.com` 视频实测与本规则无关，不拦。

- **美团**：12.70.401 二进制明文段（67 MB）直接含广告接口路径，全部实测在线：`adapi.waimai.meituan.com/adhub/v1/getAds`、`adhub-cloud.sankuai.com/adhub/v1/getAds`、`contents.meituan.com/commerce/launch/ad/*`（启动广告）、`mapi.meituan.com/baymax/mtbizer/mtdealad.bin`、`apihotel.meituan.com/campaigns/v1/adverts/*`、`apitrip.meituan.com/freetour/api/ad/common`（门票）。包内没有任何第三方广告 SDK，美团广告是自建体系，只能按接口路径拦。素材 CDN（`p0/p1/s3plus.meituan.net`）不动。

- **拼多多**：8.34.0 **网络层去广告不可行**，结论来自实测。主二进制 FairPlay 加密 + 字符串加固，全包只扒出 7 个业务域名，`GDTMob`/`BUAdSDK`/`Pangle`/`Mintegral`/`AppLovin` 全部零命中。真机抓包（冷启动 + 刷两屏，480 条请求）只抓到埋点：`th-b.pinduoduo.com/t.gif`、`ta.pinduoduo.com/t.gif`、`abtk.pinduoduo.com/t.gif`、`apm-a.pinduoduo.com`、`xg.pinduoduo.com`。业务与广告流量走自有 HTTPDNS + 自建网络栈（域名加密成不可逆哈希后裸 IP 直连），系统代理一条都没收到。真要去广告只能改包注入，成本与风控风险都高，不做。

- **全民K歌**：11.5.38 静态分析 + 两轮真机抓包。广告配置 JSON 落在明文段，直接可读（`adDomain` 指向 `ssp.tencentmusic.com`，穿山甲 `mediumId 5147861`）。抓包补出关键三点：① `ad.tencentmusic.com/sdk/config` 是真正的 SDK 配置入口，静态字符串里不在前列；② `mc.tencentmusic.com` 与 `ad.tencentmusic.com` 是同一接口的两个源，只拦一个另一个照常下发；③ HTTPDNS 把广告域名解析成 `101.226.142.110` 后裸 IP 直连，`DOMAIN` 匹配不到，必须加 `IP-CIDR,101.226.142.110/32,REJECT,no-resolve`。不拦 `qkcdn6-media`（作品/开屏视频共用 CDN）、`kge-resource1`（音效贴纸）、`kg.qq.com` 系（主业务）。**验证陷阱**：开屏素材下载到本地，改完规则必须先清缓存或重装再测，否则旧素材照播会被误判成没生效。

- **什么值得买**：11.2.7 解包 + 接口实测。包内有 `CSJAdSDK.bundle`、`GDTMobSDK`、`TXVodPlayer`、`SensorsAnalyticsSDK`；`NBResource.bundle/urlConfig.json` 与 `SmartLink.bundle/alsl_matrix_app.json` 给出台淘跳转 host。绝大多数接口要签名（返回 `Sign param not enough`），只有 `haojia.m.smzdm.com/detail_modul/{user_related_modul,other_modul}` 可直连，拿到真实结构（`data.super_coupon`、`data.detail_float`、`data.banner.banner[]`）。其余接口字段名来自可莉 2025-11-27 版与 blackmatrix7 `AdvertisingScript.conf` 双份交叉，属**未实测**。三条刻意不套上游：不按 `zz_type` 白名单过滤首页（会连直播、榜单一起干掉）、不拦 `h5.smzdm.com/user/coupon/coupon_list`（那是优惠券功能）、不碰 `*.zdmimg.com`（正片图与广告图共用域名）。

- **淘宝**：抓包 + 包内字符串。10.69.16 冷启动 5 次均无开屏（无现象可处理），信息流接口抓不到——主 API 走自建网络栈，WiFi 代理只收到埋点。能确认的只有三组：`h-adashx.ut.taobao.com/upload`（阿里妈妈曝光/点击上报，单次冷启动 24 个 POST）、`click.mz.simba.taobao.com`（广告点击跳转，IPA 内 9 处硬编码）、`ulk.alimama.com` / `tfc.alimama.com`（联盟链接，applinks 声明）。广告 SDK 是阿里妈妈 `Munion`，开屏模块是 `BootImage`，素材地址全部由配置下发，二进制里没有广告 URL，不做无凭据猜测。

- **Top Widgets⁺**：3.0.5 解包。`Frameworks/` 内有 AnyThinkSDK、SmartdigimktSDK、GDTMobSDK、AppLovinSDK，外加 8 个广告资源 bundle（`CSJAdSDK`、`PAGAdSDK`、`MTGResources`、`UnityAdsResources`、`baidumobadsdk`、`AdsGlobalSDK`）。最硬的证据在热更包里：`Apollo_Apollo.bundle/LocalResource.data` 是个 zip，里面的 Vue 组件是明文（JS 不加密），`banner-advertise.vue.js`、`candysign-ad.vue.js`、`useRewardAD.ts.js`、`useSaveAd.ts.js`、`useADUnlock.ts.js` 明确写着看广告解锁和保存前插广告两条链路，`useADUnlock` 里还有 `["苹果搜索广告","巨量引擎"]` 的 24 小时解锁窗口。主二进制与全部 SDK 框架 `cryptid=1`，没有接口路径，所以只做域名层。不拦 `api.topwidgets.com`（实测返回 `{"ret":-9,"msg":"签名不能为空"}`，是签名业务接口）、`oss.topwidgets.com` 与 `storm-oss*`（组件素材与音效 CDN，拦了白屏）、`detailroi.com`（数数科技统计，不是广告）。

- **闲鱼**：7.29.50 解包 + 上游双份交叉。包内 `FishSplashAd.bundle/` 是一整套 Lottie 开屏交互模板（`swipe`/`shake`/`roll`/`yaw`/`3in1`），`home_container_coldstart_data.json` 里直接出现 `style_masonryLayouts_1.0_mamaAD`、`idlefish_home_local_ad_banner_d3`。mtop 接口全部要签名（`FAIL_SYS_API_NOT_FOUNDED`），拿不到响应结构，所以 12 条 jq 全部按「字段缺失即保留」防御式编写，字段名来自可莉 beta 与墨鱼 V1.0.11 交叉，属**未实测**。三条刻意不同：不封 CSJ/KS/GDT 三家 SDK 域名（开屏有它们兜底，封了卡加载态）、不套「我的」页模块白名单、不套订单页 `components` 白名单——都会删掉正常入口。首页顶部 Tab 只清 `showInfo.titleImage` 的配图字段，不删 Tab 本身（上游一种剔 `bizCode != "saveMoney"` 会只剩一个 Tab，且 `saveMoney` 在本地实为搜索卡的省钱标签字段，同名不同义）。

### 已放弃的方向

- **发现精彩（广发）开屏**：网络侧规则无效，已确认三次。飞行模式冷启动仍有开屏；卸载重装首次启动仍有；mitmproxy 对素材域名返 403 并清零 `advertiseStatus`/`countDown`/`popTimes`、清空素材列表，开屏照常。整个启动过程没有任何素材下载请求，包内搜广告文案零命中但 `Assets.car` 里有「跳过」文案——原生 UI 壳 + 素材走不经系统代理的通道（QUIC 或自建栈）。`rvictl` 在 macOS 27 已移除，无法全量抓包确认。只能改包，成本高于收益。

## 收录原则

- 只写验证过的规则。域名和路径必须有出处（App 内置配置、抓包、二进制字符串），不靠猜；拿不到证据的部分在注释里标「未实测」并写清失效表现。
- 优先连接层 `REJECT`。能用域名拦住的就不启用 MITM，不碰证书。
- 必须改响应体的，用 `body-rewrite` 精确到字段，字段不存在时保持原响应不变。
- 风险面（正片 CDN、反作弊域名、内容白名单）在注释里写「刻意不拦」并说明原因。
- 不涉及付费内容与账号权益。去广告只去客户端侧的广告请求。

## 新增一个覆写

1. `Stash/<id>.stoverride`，元数据九项填全：

   ```yaml
   name: '应用名 去广告'
   desc: '一句话说清拦什么、不碰什么。'
   author: 'ZJ-zhangcn'
   homepage: 'https://github.com/ZJ-zhangcn/Stash-AdBlock'
   icon: 'https://zj-zhangcn.github.io/Stash-AdBlock/icons/<id>.jpg'
   openUrl: 'https://apps.apple.com/app/id<应用ID>'
   category: '去广告'
   date: 'YYYY-MM-DD'
   version: '1.0.0'
   ```

2. 图标自托管：180×180 的 `<id>.jpg` 放 `icons/`。能从 IPA 取就从 IPA 取（`sips -s format jpeg -z 180 180 AppIcon60x60@2x.png --out icons/<id>.jpg`）。
3. `plugins/<id>.lpx`：规则照搬，去掉 `no-track`；`DOMAIN-REGEX` 拆成逐条 `DOMAIN`；jq 程序用反引号原始字符串原样搬（不转义双引号），保证两侧逐字节一致。
4. `tests/<id>.py`：断言规则类型、策略、不误拦业务域、每个代表域被覆盖、jq 能编译且行为正确，最后用 `check_loon_parity()` 校验两侧逐条一致。
5. `python3 gen_site.py && python3 check.py` 全绿，提交后补进上面的表格。

## 校验

```bash
python3 check.py
```

覆写侧：元数据九项齐全、`icon` 文件真在 `icons/`、规则类型在 Stash 白名单、`DOMAIN-REGEX` / `URL-REGEX` 能编译、`url-rewrite` 动作合法、`response-jq` 能被真实 `jq` 编译、规则不重复、每条覆写都有同名插件。

插件侧：`#!` 必填项、没混进 Stash 专有的 `no-track` / `#!openUrl`、Loon 规则类型白名单、`URL-REGEX` 与响应脚本的域名都在 `[MitM]` 里、`script-path` 指向的本地脚本存在，并跑一遍 `scripts/test_*.js`（回放真实响应体）。

`tests/*.py` 各自独立跑，覆盖具体 App 的行为断言和双侧一致性。

## 边界

- 域名随 App 版本变化。升级后广告回归，重新比对 App 内置配置再更新。
- 某个位置出现白屏或无限加载，说明它把「广告加载成功」当必要条件；此时改用 `body-rewrite` 清字段，不要直接 `REJECT`。
- 开屏素材常被缓存到本地，改完规则先清缓存或重装再测，否则会误判成没生效。
