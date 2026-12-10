# Loon 通用去广告规则集

Loon 通用去广告规则集。域名层拦截，**不需要证书、不开 MitM**，装上即生效。

规则数据不是我手写的，全部由 `tools/build.py` 从两份公开上游生成：

- [anti-AD](https://github.com/privacy-protection-tools/anti-AD)（GPL-3.0）— `surge2.txt`
- [blackmatrix7/ios_rule_script](https://github.com/blackmatrix7/ios_rule_script)（GPL-3.0）— `rule/Loon/Advertising/Advertising_Domain.list`

只做去重、格式转换、脏数据过滤和业务域白名单，不改判定逻辑。**上游域名清单的版权归原项目**，本仓库只提供 Loon 可用的成品。

## 三档，按误拦风险从低到高

| 档 | 文件 | 规则数 | 说明 |
|:--|:--|--:|:--|
| **完整档** | `Loon/AdRules/rules/full.list` | 309,160 | 两源**并集**，覆盖最全。**默认装这个** |
| 核心档 | `Loon/AdRules/rules/core.list` | 83,341 | 两源**交集**。只收两家都认可的广告域，误拦概率更低 |
| 轻量档 | `Loon/AdRules/plugins/AdBlock-Core.lpx` | 13,362 | 标签级命中广告语义或已知广告根域。零配置一键开关，覆盖主流 SDK |
| 关键词档 | `Loon/AdRules/rules/keyword.list` | 275 | `DOMAIN-KEYWORD` 匹配域名任意位置，**默认别装** |

要最全面就装完整档。撞到误拦换成核心档，或按下面「放行」加本地规则。
想省事、不想改主配置就装轻量插件——它能盖住绝大部分开屏与广告 SDK。

## 安装

### 方式一：插件（最省事，自包含）

Loon → 插件 → 添加插件 → 粘贴 raw 地址。停用/换档只动一个开关，不用改主配置。

```
https://zj-zhangcn.github.io/Stash-AdBlock/AdRules/AdBlock-Core.lpx
```

### 方式二：规则集

规则集文件本身不带策略，策略写在订阅行末尾（Loon 官方格式 `规则地址,策略`）。

Loon → 配置 → 规则 → 规则集 → 添加（完整档，覆盖最全）：

```
https://zj-zhangcn.github.io/Stash-AdBlock/AdRules/full.list,REJECT
```

保守一点就把 `full.list` 换成 `core.list`。两份别同时开，重复加载没意义。

### 方式三：本地文件

`Loon/AdRules/plugins/AdBlock-Core.lpx` 用 AirDrop 或「文件」App 存到 iPhone，Loon 插件页右上角 → 从文件导入。

## 放行误拦

Loon 的优先级是 **本地规则 > 插件 > 规则集**。发现某个 App 坏了，在本地规则最前面加一条：

```
DOMAIN-SUFFIX,坏掉的域名.com,DIRECT
```

不知道是哪个域名：Loon 请求详情里找结果为 `REJECT` 的那条。

## 已知上限

- **只有域名层**。页内广告、自家域名下的广告位（如 `api.某app.com/ad/list`）拦不掉，那需要 MITM + 响应改写，按 App 单独做，见 [Stash-AdBlock](https://github.com/ZJ-zhangcn/Stash-AdBlock)。
- **开屏素材有缓存**。改完先清 App 缓存或重装再测，否则旧素材照播，会误判成没生效。
- **白屏比广告更糟**。少数 App 把「广告加载成功」当成页面渲染的必要条件，被拦后无限转圈。遇到就把该域名加进放行。
- **上游域名随版本漂移**，定时重跑 `tools/build.py` 更新。

## 自建

```bash
python3 Loon/AdRules/tools/build.py    # 拉上游、生成 Loon/AdRules/{rules,plugins}/
python3 Loon/AdRules/tools/check.py    # 语法 + 白名单 + 必拦域 + 插件⊆完整档
```

`check.py` 会拦住三类会静默出问题的情况：非法规则行、白名单业务域被拦（装上当天坏支付/聊天）、插件混进完整档里没有的域名。

## 仓库结构

```
rules/core.list        核心档（交集）
rules/full.list        完整档（并集）
rules/keyword.list     关键词档（可选，高风险）
plugins/AdBlock-Core.lpx  轻量档插件
tools/build.py         生成器，唯一数据入口
tools/check.py         校验
```