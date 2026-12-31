# 上传 / 发布清单（给作者自己看的，上传时可删）

## 1. 目录就是仓库根

把本文件夹（`model-quota-board/`）整个作为一个 GitHub 仓库内容上传即可，默认分支用 `main`。
上传前确认没有把 `src/config.json`（本地实际配置）带上去——它在 `.gitignore` 里，用 git 提交会被忽略；如果用网页拖拽上传，请手动跳过它（只传 `config.example.json` 就行）。

## 2. 上传后建议补两样

- 仓库简介（About）：`读本机 WorkBuddy 会话记录，估算模型额度窗口的小看板（个人自用，非官方）`
- 话题标签：`workbuddy` `quota` `token` `dashboard` `python`
- 读一下 `DISCLAIMER.md`，确认 README 顶部的免责声明在显眼位置。
- 截图（可选）：把看板折叠态、展开态各截一张放 `docs/`，README 里引用。

## 3. Skill 怎么发

`SKILL.md` 单独拿去用即可：别的用户把它放进自己的 WorkBuddy Skill 目录（`~/.workbuddy/skills/model-quota-board/SKILL.md`），或者在对话里把它贴给自己的 AI。它的作用不是直接给结果，而是让对面的 AI 知道“该去读哪些文件、用什么规则、怎么校准、怎么做成看板”。

## 4. 发布前的最后检查

- 搜一下仓库里不该出现“个人用户名 / 本机目录名 / 密钥”（例如搜你电脑的用户名）；应为空。
- `python src/cli.py`、`python src/calibrate.py --model deepseek-v4.1-flash` 能跑。
- 仓库内没有 API Key、账号、会话内容。

## 5. 发布入口（2026-12-31 查到的）

- **GitHub**：无门槛，网页上传文件夹或 git push 都行。本机有 `git` 但没登录 GitHub / 没装 `gh`，所以需要你自己建仓库并推。
- **WorkBuddy 官方技能/专家市场**：有发布入口（技能市场/专家市场），但据公开踩坑文，需要开发者认证 + 特定 SKILL.md 头部字段（至少 name、display_name、description、description_zh、version、author 等）+ zip 打包 + 审核（可能多个工作日）。本仓库的 `SKILL.md` 是“本地技能”格式（只有 name、description），要走市场得先按官方 schema 补头部、打 zip；且是否对个人开放自助提交未确认。建议先走 GitHub，再考虑市场。
- **小红书**：只能发笔记（文字+截图），放 GitHub 链接引导；需要你自己账号发，AI 不能代发。

## 6. 国内网络 / 第一次用，选哪个平台（2026-12-31 实测）

本机实测连通情况：
- github.com ≈2 秒能打开；但 raw.githubusercontent.com 8 秒超时（打不开）；
- gitee.com ≈2.9 秒；cnb.cool（腾讯）≈0.5 秒，最快。

建议：
- **第一次用、想省事** → 用 **Gitee（码云）**：手机号注册，右上角 “+” → 新建仓库（选公开）→ 仓库页里上传文件（把本文件夹里的内容传上去）→ 完成。中文界面、国内访问快。
- **GitHub** 也能用：本仓库 README 全用相对链接、没引用 raw 图片，所以在 GitHub 上显示不受 raw 超时影响；只是网页上传如果慢就多等或换时间。
- 上传前记得跳过 `src/config.json`（本地实际配置）；用一个打好的 `model-quota-board.zip` 直接上传/分享也行——zip 里已经剔除了 config.json 和缓存（在 `outputs/model-quota-board.zip`）。
- 代码里没有写死 GitHub 地址，托管在 Gitee / CNB 一样能用。
