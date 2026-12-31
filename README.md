# model-quota-board · WorkBuddy 模型额度小看板

> 个人自用、开放共享的小工具：读本机 WorkBuddy 会话记录，粗估某个模型“这个窗口用了多少、还剩多少、几点重置”，用一个可折叠的小方块常驻屏幕。
>
> ⚠️ **使用前必读**：[`DISCLAIMER.md`](./DISCLAIMER.md)。一句话版：**非官方、无关联；数字是个人经验估算，仅作心里有数，不保证准确，不构成官方额度，也不提供任何突破限额的方法。**

## 它是什么

- 一个**小看板**：折叠时是一行小条（状态点 + 百分比 + 已用/上限），点一下展开详情（进度条、窗口起点、到期时间、近 1 小时用量）；可拖动、可置顶、右键菜单。
- 一个**Skill 文档**（[`SKILL.md`](./SKILL.md)）：把“怎么从会话记录里推额度规则、怎么校准、怎么做成插件”的方法写清楚，**换任何模型都照着来**；不写死任何路径、模型名或额度。
- 配套**插件模板**：安装后，WorkBuddy 会话启动/发消息时自动把看板拉起来；WorkBuddy 关闭后看板自己退出。不需要开机自启，也不额外跑守护进程。

**不耗 token**：脚本与看板都是纯本地 Python，只读本机会话记录，不调用任何模型、不联网。

## 怎么用（两条路，任选）

### 路 A：让 AI 帮你装（推荐，适合不想碰命令行的人）

把 [`docs/INSTALL_FOR_AI.md`](./docs/INSTALL_FOR_AI.md) 整段发给 WorkBuddy，它会读本仓库、按步骤给这台机器配置好。

### 路 B：自己手动

1. 先装一个带 tkinter 的 Python（Windows 版 python.org 安装包默认带）。
2. 在 `src/` 下创建 `config.json`（照 [`src/config.example.json`](./src/config.example.json) 改），里面是 `models` 数组，**想盯几个模型就写几个**：
   - `model`：会话记录里的 `requestModelId`，比如 `deepseek-v4.1-flash`；
   - `label`：显示名字；`short`：折叠条上的缩写（如 `DS`，可省）；
   - `cap`：这个模型一个窗口的大致上限（token 数，经验值）。
   - 旧写法（单个 `model` + `label` + `cap`）也还认。
3. 命令行看结果：`python src/cli.py`（`--list` 可以列出你近 30 天用过的模型）。
4. 对每个模型校准上限：`python src/calibrate.py --model <模型名>`，按它给出的中位数填进该模型的 `cap`；`python src/calibrate.py --check` 会一次校验全部。
5. **完全退出 WorkBuddy** → 双击 `install.bat` → 重新打开 WorkBuddy，发一条消息，看板就会出现。

手动开看板（不装插件）：`python src/dashboard.py`；右键看板有“退出”。

## 原理（一句话版）

从会话记录里发现：模型额度是 **24 小时窗口、按窗口第一次请求起算**，窗口内 token 用量到某个值（DeepSeek-V4.1-Flash 实测约 **2 亿**）就触发 429，并锁到窗口结束；窗口到期清零，等下一次请求开新窗口。限额是“账号 + 模型”维度。**这个结论来自作者自己的有限样本，别的账号/模型未必一样**，所以才有下面的校准步骤。

细节与换模型：见 [`docs/ADAPT_GUIDE.md`](./docs/ADAPT_GUIDE.md)。运行中怀疑数字不对时，先跑 `python src/calibrate.py --check` 自检（相符 / 不符 / 无样本三档，能识别“有 429 但只到 8 成”和“超线却没见过 429”两种不吻合）；看板出现 `⚠` 也是同一套判定在提示，按 [`SKILL.md`](./SKILL.md) 第八节重校。手动运行 `python src/dashboard.py` 不会因为 WorkBuddy 没开就退出；被插件拉起时（带 `--autostart`）WorkBuddy 关了它会自己退。

## 目录

```
README.md  DISCLAIMER.md  LICENSE  SKILL.md
docs/  INSTALL_FOR_AI.md  ADAPT_GUIDE.md
src/   quota_core.py  cli.py  calibrate.py  dashboard.py  config.example.json
src/plugin/   插件模板 + install_plugin.py（注册到 WorkBuddy 本地插件市场，可卸载）
```

## 已知局限（请务必知道）

- 只统计本机 WorkBuddy 的会话记录；别的设备、别的入口的用量看不到。
- 窗口边界、用量是按本机记录的请求时间近似算的，会比服务器收到请求的时间晚几秒到几分钟，所以“窗口起点/到期”和真实值有几分钟误差。
- `cap` 只是经验阈值：没撞过 429 的模型无法校准，只能先用参考值、等撞一次再看。
- 不同模型额度差距很大（作者实测 DeepSeek-V4.1-Flash 约 2 亿/窗口；Kimi-K3.1-Pro 只用了约 490 万就触发，明显另一档），不要拿一个模型的数套到另一个模型上。
- 平台规则、模型清单、账号档位都会变；失效了请重新校准或开 Issue。

## 卸载

**完全退出 WorkBuddy** 后双击 `uninstall.bat`（会删掉注册项与安装的插件目录，原始配置备份留在 `~/.workbuddy/plugins/_backup_quota_board/`）。

## 许可

MIT。使用即表示你已阅读并理解 [`DISCLAIMER.md`](./DISCLAIMER.md)。
