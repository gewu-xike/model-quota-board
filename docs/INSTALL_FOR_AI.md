# 给 AI 的安装说明（请整段交给你的 AI 助手）

你是运行在用户电脑上的 AI 助手。用户想安装“WorkBuddy 模型额度小看板”（本仓库）。请按下面步骤做，**先跟用户说明本工具是非官方的、只读本地记录、结果只是估算参考（没有 429 样本的模型不能保证数值）**，然后照做。

## 0. 先定位

- 确认系统是 Windows，且存在 `%USERPROFILE%\.workbuddy\projects`（WorkBuddy 会话记录目录；可读即可）。
- 找一个**带 tkinter** 的 Python：`python -c "import tkinter"` 或 `py -3 -c "import tkinter"`。都没有就告诉用户需要安装 python.org 的 Windows 版 Python（默认带 tkinter），别硬装。
- 找到本仓库所在目录（下称 REPO，里面有 `README.md`、`src/`）。

## 1. 配模型与上限（src/config.json）

1. `python REPO/src/cli.py --list` 看用户近 30 天用过的模型名。
2. 请用户确认要盯哪个模型（默认示例是 `deepseek-v4.1-flash`）。
3. `python REPO/src/calibrate.py --model <模型名>`：
   - 有样本且集中 → 把中位数写进 `config.json` 的 `cap`；
   - 没样本 → 先用示例值，并明确告诉用户“仅参考，等你真撞一次 429 再校准”。
4. `config.json` 字段：`model`（requestModelId）、`label`（显示名）、`cap`（tokens，经验值）。
5. 跑 `python REPO/src/cli.py` 核对输出是否正常。

## 2. 安装随 WorkBuddy 自启的插件

1. **让用户完全退出 WorkBuddy（右下角托盘也要退出）**——运行中改设置可能失败。AI 你自己也是跑在 WorkBuddy 里的，所以：先把命令和说明给用户，让用户退出后自己双击 `REPO/install.bat`（或退出后进来再让你运行 `python REPO/src/plugin/install_plugin.py`）。
2. 安装脚本会自动：备份 `~/.workbuddy/plugins/` 与 `~/.workbuddy/settings.json` → 写入 `marketplaces/quota-board-local`、`cache/...` → 更新 `known_marketplaces.json`、`installed_plugins.json`、`settings.json(enabledPlugins)`。
3. 装完重开 WorkBuddy，发一条消息；后台出现 `pythonw` 进程且屏幕右下角出现折叠小条 → 成功。
4. 没出现时查：`enabledPlugins` 里 `quota-board@quota-board-local` 是否 true；`known_marketplaces.json` 是否有 `quota-board-local`；缓存目录里有 `dashboard.py`、`launch.sh`、`python_path.txt`；或让用户直接跑 `python REPO/src/dashboard.py` 看报错。

## 3. 改配置 / 卸载

- 改模型或上限：编辑 `~/.workbuddy/plugins/cache/quota-board-local/quota-board/1.0.0/config.json`（或改 REPO/src/config.json 后重装），重开 WorkBuddy。
- 卸载：完全退出 WorkBuddy 后双击 `REPO/uninstall.bat`（删注册项与安装目录；备份留在 `~/.workbuddy/plugins/_backup_quota_board/`）。
- 手动开看板：`python REPO/src/dashboard.py`。

## 3.5 以后的自检

以后用户再问你额度/限流的事，或你发现新的 429，先跑 `python REPO/src/calibrate.py --check`：相符就照常查；不符（退出码 2）就按 `SKILL.md` 第八节改 `config.json` 的 cap 并告诉用户；无样本（3）就别改、标注仅参考。

## 4. 红线

- 只读会话记录；不联网、不上传、不改会话文件。
- 不承诺准确、不冒充官方、不提供任何绕过限额的做法；给用户的说明里带免责声明（见 `DISCLAIMER.md`）。
- 没验证过的模型/数值别写死成“官方额度”。
