# Stash-AdBlock

按 App 拆分的去广告覆写集合，Stash 和 Loon 各一份。能用连接层 `REJECT` 解决的就不上证书。

在线画廊：**https://zj-zhangcn.github.io/Stash-AdBlock/**

## 安装

地址同源，只有文件名不同，把 `<id>` 换成下表的名字：

- Stash：`https://zj-zhangcn.github.io/Stash-AdBlock/Stash/<id>.stoverride`
- Loon：`https://zj-zhangcn.github.io/Stash-AdBlock/plugins/<id>.lpx`

Stash → 覆写 → 添加 → 粘贴 URL；Loon → 插件 → 添加插件 → 粘贴 URL。

### 通用去广告（不分 App，域名级）

不针对某个 App，直接拦广告联盟与广告 SDK 域名的完整档在另一个仓库维护（309k 条，**不需要证书**）：

- Loon：`https://raw.githubusercontent.com/ZJ-zhangcn/clash-rules/main/rules/loon/Customer-AdBlock-Full.lsr,REJECT`
- Clash：`https://raw.githubusercontent.com/ZJ-zhangcn/clash-rules/main/rules/clash/Customer-AdBlock-Full.yaml`

细节见 [clash-rules](https://github.com/ZJ-zhangcn/clash-rules)。本仓库只做按 App 拆分的精细覆写。

| App | id | 拦什么 |
|:--|:--|:--|
| 高德地图 | `Amap` | 冷启动阿里妈妈开屏广告请求（需证书） |
| 哔哩哔哩 | `Bilibili` | 推荐流广告卡、开屏、竖屏 story 广告项、底栏五个可关 tab（需证书） |
| 招商银行 | `CMB` | 开屏（需证书） |
| 发现精彩 | `CGB` | 开屏素材目录 `popupads`（URL-REGEX）+ 首页浮窗广告 `advertisementData` 置空（需证书，只 MitM `wap.cgbchina.com.cn`） |
| 携程旅行 | `Ctrip` | 开屏/信息流广告（TripMob `tripAds` 回空 JSON）与广告曝光像素 `ma-adx.ctrip.com` 整域（需证书，只 MitM `m.ctrip.com`） |
| 得力e+ | `Deli` | TopOn（anythinktech/statisticslinks/toponad）/GDT/灵叶/穿山甲/快手等广告域名，另含解密版 3.6.0 确认的 AdScope、BeiZi/ADN、Wangmai ADX 与 Oct 素材 CDN |
| 番茄小说 | `DragonRead` | 巨量广告网关、小游戏广告位、广告签名、章末广告视频（需证书） |
| 红果短剧 | `Hongguo` | 字节广告网关 ads*.zijieapi、广告与 SDK 签名、广告联盟与预加载（需证书） |
| 中国联通 | `ChinaUnicom` | 穿山甲 CSJAdSDK 6.7.2 的取广/上报与素材 CDN、首页 marketing bits、开屏（accountListData.htm 的 adv.startup_adv 置空） |
| 抖音 | `Douyin` | 开屏/信息流广告接口 /api/ad/ 族、ad.zijieapi 整域、穿山甲取广与素材；推荐流响应删 is_ads 混排广告条目（需证书） |
| Discord | `Discord` | Quests 激励广告全接口（`/quests/` 与 `/ads/` 改写为空 JSON + 拒 QUIC）与安装归因域 `app.adjust.com`、`appsflyer.com`、`appsflyersdk.com`（需证书） |
| 肯德基 | `KFC` | 动态广告服务 `dynamicad.kfc.com.cn` 整域（开机屏、首页弹屏与 AI 弹屏、首页个性化广告、胶囊、点餐/支付页广告），广告 A/B 路由 `abplatform.yumchina.com`，事件跟踪 `tracking.kfc.com.cn`、`tracking.pizzahut.com.cn` 与 TalkingData 上报 `trackingprd.hwwt8.com` |
| 得物 | `Dewu` | 开屏、首页/我的页/tab 弹窗与广告浮层、订单确认弹窗、优惠券模块、搜索热词与底纹词（清空 data）；我的页/钱包页/发现页推广入口精简，并剔除信息流显式 isAdv/advVo/advModel 广告项（需证书） |
| 汇率磁贴 | `ExchangeRateTile` | 首页一块 Tile，每行一个币种显示 1 单位 = 多少 CNY（仅 Stash） |
| Google 地区域名 | `Google` | 把仍在 200 的 google.com.hk / google.cn 302 到 google.com（其余 ccTLD Google 官方已 301；需证书） |
| 媒体解锁磁贴 | `MediaUnlockTile` | 八块 Tile：B站港澳台、YouTube Premium、ChatGPT Web、ChatGPT App（各自带地区）、Gemini、Netflix（全解锁 / 仅自制剧）、Disney+、TikTok；先跑那块并发跑完 8 项并共享快照（按出口 IP），其余磁贴直接读（仅 Stash） |
| 盒马 | `Hema` | 开屏广告（视频 CDN 域名层 + 开屏场景），首页/搜索/我的/购物车瀑布流/门店页/新版频道的广告与营销位（需证书） |
| 京东 | `JD` | 开屏投放策略接口 + 竖图素材；请求脚本剥离 16.2+ 网关加密协商头，响应脚本清首页/我的页/订单物流推广楼层、详情直播讲解与广告字段（需证书） |
| 美团 | `Meituan` | 外卖/启动/交易/酒店/门票/点评/猫眼广告接口（HTTPS 路径需证书） |
| missav.ai | `Missav` | 页面内嵌广告联盟、弹窗跳转、直播引流域名（9 个） |
| jable.tv | `Jable` | 六家广告联盟 + Google IMA 前贴片 + CSS 收空槽（侧栏赞助卡/横幅/方图） |
| hanime1.me | `Hanime` | JuicyAds / Impact / bluetrafficstream + CSS 收 92px 横幅条与播放页方图 |
| Pornhub | `Pornhub` | 站内广告接口改为空数组 + trafficjunky / fluxtrck 联盟域名（需证书） |
| 拼多多 | `PDD` | QUIC 降级 + 广告 SDK/素材域；首页横幅、底栏、搜索扩展、个人中心推广、订单营销卡与聊天推广响应净化（需证书） |
| 起点读书 | `Qidian` | 起点广告接口与穿山甲渲染资源（需证书） |
| 七猫小说 | `Qimao` | 自营广告平台 `a6-remad.qm989.com`·`t-remad.qm989.com`、旧广告 SDK `52qumao.com` 整域，以及 QMAd 聚合的穿山甲 / 优量汇 / 快手 / 百青藤 / 京东 / TanX·UBiX / 汇川·UC / 趣盟 / 1rtb / iytcdn / wearewinner / Umeng DSP 广告域名 |
| 全民K歌 | `QQKSong` | TMEAdSDK 配置与请求、优量汇、京东 DSP、腾讯广告监测 |
| 夸克 | `Quark` | 开屏 `splash.quark.cn`、神马汇川原生广告、卧龙/有连竞价与内置 7 家广告 SDK 域名（纯域名 REJECT，不需证书） |
| 什么值得买 | `SMZDM` | 首页/好价/百科广告卡、开屏（含穿山甲/优量汇取广）、悬浮推广（需证书） |
| 淘宝 | `Taobao` | 阿里妈妈曝光/跳转/联盟域 + 首页、搜索、订单推荐、详情页、购物车与消息响应净化（需证书） |
| Top Widgets⁺ | `TopWidgets` | 八家广告 SDK 域名（TopOn/GDT/穿山甲·Pangle/AppLovin/Mintegral/Unity·LevelPlay/百青藤/AdMob）；广告配置 /bff/advertisement/query 的 data 置空（需证书） |
| 闲鱼 | `Xianyu` | 开屏、首页信息流与轮播广告卡、关注流推广、搜索竞价位（需证书） |
| 下厨房 | `Xiachufang` | 开屏广告调度（gdt/toutiao/beizi/adcombo/gromore/edimob 聚合）、首页厨艺展横幅与活动卡、信息流广告位、详情页底部广告、课堂插屏（需证书） |
| X（推特） | `X` | Google AdMob 的 SSP 原生广告位（首页 / 会话 / 沉浸 / 个人页 / Spotlight）取广域 + X 广告归因域 `analytics.twitter.com`·`analytics.x.com`、`static.ads-twitter.com`；另过滤 **x.com 网页版**时间线的推广推文/推广趋势（Safari、主屏 Web App；需证书）。原生 App 时间线推广贴走证书固定的 `api.twitter.com`，未覆盖 |
| 铁路12306 | `12306` | BeiZi/AdScope 开屏 SDK 域名 + 开屏广告列表与首页运营请求精确覆写；不拦购票、登录和订单业务（需证书） |
| 菜鸟 | `CaiNiao` | 首页瀑布流、搜索栏、寄件券、发现页、开屏和会员运营位（Stash + Loon，需证书） |
| 微信 | `WeChat` | 公众号广告接口 + 腾讯广告联盟/统计域；清空底部/文中/留言区广告位与文末推荐搜索词（Stash + Loon，只 MitM `mp.weixin.qq.com`） |
| 优酷 | `Youku` | 开屏、前贴片、暂停、悬浮弹窗与首页/搜索/我的/播放页/讨论区运营位；46 项开关可单独关闭（底栏/首页/侧边栏/搜索/我的/播放/评论）；广告域名连接层拦，mtop 与 SSP 响应脚本改写（需证书） |
| YouTube | `YouTube` | 去广告 + 12 个增强开关（Stash + Loon，移植自 [your98k/Rule-Hub](https://github.com/your98k/Rule-Hub) 1.3.4） |
| 小红书 | `Xiaohongshu` | 开屏广告（`ad-splash`·`splash-online-decision`·`ad.xiaohongshu.com` 落地页·广告素材 CDN 域名层 + `splash_config`/系统配置响应改写）、首页信息流 `ads_info` 赞助笔记、`v1/ads` 与视频取广路径回空 JSON、Google Ads 应用转化域（需证书，只 MitM `edith.xiaohongshu.com`） |

需证书的装完要在客户端开启 MitM 并信任证书。

## 注意事项

- 开屏素材常被缓存到本地。改完规则先清 App 缓存或重装再测，否则旧素材照播，会误判成没生效。
- 某个位置出现白屏或无限加载，说明它把「广告加载成功」当必要条件。此时改用 `body-rewrite` 清字段，不要直接 `REJECT`。
- 域名随 App 版本变化，升级后广告回归属正常，等更新即可。
- 只去客户端侧的广告请求，不涉及付费内容与账号权益。

## 仓库结构

```
Stash/<id>.stoverride   Stash 覆写
plugins/<id>.lpx        Loon 插件，同规则换语法
icons/<id>.jpg          自托管图标
tests/<id>.py           行为断言 + 双侧一致性
site/                   在线画廊
gen_site.py             从覆写/插件头部生成 site/plugins.json
check.py                全仓校验
```

`site/plugins.json` 由 `gen_site.py` 生成，不手写。改完规则提交后 Actions 自动重新生成并部署。

本地预览（`fetch` 不能用 `file://`）：

```bash
python3 gen_site.py && cd site && python3 -m http.server 8000
```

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

2. 图标 180×180 放 `icons/<id>.jpg`：

   ```bash
   sips -s format jpeg -z 180 180 AppIcon60x60@2x.png --out icons/<id>.jpg
   ```

3. `plugins/<id>.lpx`：规则照搬，去掉 Stash 专有的 `no-track`，`DOMAIN-REGEX` 拆成逐条 `DOMAIN`，jq 程序用反引号原始字符串原样搬，保证两侧逐字节一致。
4. `tests/<id>.py`：断言规则类型与策略、不误拦业务域、每个代表域被覆盖、jq 能编译且行为正确，最后 `check_loon_parity()` 校验两侧逐条一致。
5. `python3 gen_site.py && python3 check.py` 全绿，提交后补进上面的表格。

## 校验

```bash
python3 check.py
```

查元数据齐全、图标文件存在、规则类型与正则合法、`response-jq` 能被真实 `jq` 编译、每条覆写都有同名插件、Loon 侧没混进 Stash 专有字段、`[MitM]` 覆盖到需要解密的域名。`tests/*.py` 各自独立跑。
