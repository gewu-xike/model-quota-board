# -*- coding: utf-8 -*-
"""把额度看板注册为 WorkBuddy 本地插件（仅 Windows；需要带 tkinter 的 Python）。
用法（先完全退出 WorkBuddy 再运行）:
    python install_plugin.py
卸载:
    python uninstall_plugin.py
"""
import os, sys, io, json, shutil, subprocess, datetime, argparse

HERE = os.path.dirname(os.path.abspath(__file__))   # src/plugin = 插件模板
SRC = os.path.dirname(HERE)                          # src
MARKET = "quota-board-local"
PLUGIN = "quota-board"
VERSION = "1.0.0"
WB = os.path.join(os.path.expanduser("~"), ".workbuddy")
PLUG = os.path.join(WB, "plugins")


def load(p):
    return json.load(io.open(p, encoding="utf-8"))


def save(p, d):
    tmp = p + ".tmp"
    io.open(tmp, "w", encoding="utf-8").write(json.dumps(d, ensure_ascii=False, indent=2))
    os.replace(tmp, p)


def wb_running():
    try:
        out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq WorkBuddy-app.exe", "/NH"],
                             capture_output=True, timeout=10,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
        return b"workbuddy-app.exe" in out.lower()
    except Exception:
        return False


def build_plugin_dir(dest, pyw):
    """把模板 + 核心脚本 + 配置 + python 路径记录，组装成一个插件目录。"""
    if os.path.exists(dest):
        shutil.rmtree(dest)
    shutil.copytree(HERE, dest)
    for f in ("quota_core.py", "dashboard.py"):
        shutil.copy2(os.path.join(SRC, f), os.path.join(dest, f))
    cfg = os.path.join(SRC, "config.json")
    if not os.path.exists(cfg):
        cfg = os.path.join(SRC, "config.example.json")
    shutil.copy2(cfg, os.path.join(dest, "config.json"))
    io.open(os.path.join(dest, "python_path.txt"), "w", encoding="utf-8").write(pyw.replace("\\", "/"))


def install():
    if not os.path.isdir(WB):
        print("找不到 WorkBuddy 数据目录：%s\n请先安装并运行过一次 WorkBuddy。" % WB); return 1
    if wb_running():
        print("检测到 WorkBuddy 正在运行。请先在右下角托盘完全退出 WorkBuddy，再重新运行本脚本。"); return 1
    r = subprocess.run([sys.executable, "-c", "import tkinter"], capture_output=True)
    if r.returncode != 0:
        print("当前 Python 没有 tkinter（窗口界面库），看板窗口起不来。")
        print("请改用 python.org 的 Windows 版 Python（默认带 tkinter）来运行本脚本。"); return 1
    pyw = sys.executable
    cand = pyw.replace("python.exe", "pythonw.exe")
    if os.path.exists(cand):
        pyw = cand

    mkt = os.path.join(PLUG, "marketplaces", MARKET)
    cache = os.path.join(PLUG, "cache", MARKET, PLUGIN, VERSION)
    plugdir = os.path.join(mkt, "plugins", PLUGIN)
    build_plugin_dir(plugdir, pyw)
    save(os.path.join(mkt, ".codebuddy-plugin", "marketplace.json"), {
        "name": MARKET, "description": "Local model quota board for WorkBuddy",
        "plugins": [{"name": PLUGIN, "source": "./plugins/" + PLUGIN,
                     "description": "Estimate local model quota window from session logs (personal reference only)"}]})
    build_plugin_dir(cache, pyw)

    files = {
        "known": os.path.join(PLUG, "known_marketplaces.json"),
        "installed": os.path.join(PLUG, "installed_plugins.json"),
        "settings": os.path.join(WB, "settings.json"),
    }
    bak = os.path.join(PLUG, "_backup_quota_board")
    os.makedirs(bak, exist_ok=True)
    for k, p in files.items():
        b = os.path.join(bak, os.path.basename(p))
        if os.path.exists(p) and not os.path.exists(b):
            shutil.copy2(p, b)
    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    try:
        _write_registry(files, now, mkt, cache)
    except Exception as e:
        for k, p in files.items():
            b = os.path.join(bak, os.path.basename(p))
            if os.path.exists(b):
                try:
                    shutil.copy2(b, p)
                except Exception:
                    pass
        print("写入 WorkBuddy 注册表失败：", repr(e))
        print("已把注册表文件恢复成改动前的样子。请确认 WorkBuddy 已完全退出（含托盘）后再试。")
        return 1

    print("安装完成。现在重新打开 WorkBuddy，发一条消息，看板应该会自动出现。")
    print("看板窗口的模型/上限来自插件目录里的 config.json；改完重启 WorkBuddy 即可生效。")
    print("备份在：%s" % bak)
    return 0


def _write_registry(files, now, mkt, cache):
    known = load(files["known"])
    known[MARKET] = {"manifestName": MARKET, "type": "directory",
                     "source": {"source": "directory", "path": mkt},
                     "installLocation": mkt,
                     "description": "Local model quota board", "lastUpdated": now, "autoUpdate": False}
    save(files["known"], known)

    inst = load(files["installed"])
    inst.setdefault("plugins", {})[PLUGIN + "@" + MARKET] = [{
        "scope": "user", "installPath": cache, "version": VERSION,
        "installedAt": now, "lastUpdated": now}]
    save(files["installed"], inst)

    st = load(files["settings"])
    st.setdefault("enabledPlugins", {})[PLUGIN + "@" + MARKET] = True
    save(files["settings"], st)


def uninstall():
    if wb_running():
        print("请先在右下角托盘完全退出 WorkBuddy，再运行卸载。"); return 1
    files = {
        "known": os.path.join(PLUG, "known_marketplaces.json"),
        "installed": os.path.join(PLUG, "installed_plugins.json"),
        "settings": os.path.join(WB, "settings.json"),
    }
    try:
        k = load(files["known"]); k.pop(MARKET, None); save(files["known"], k)
    except Exception as e:
        print("known_marketplaces 处理跳过：", e)
    try:
        i = load(files["installed"]); i.get("plugins", {}).pop(PLUGIN + "@" + MARKET, None); save(files["installed"], i)
    except Exception as e:
        print("installed_plugins 处理跳过：", e)
    try:
        s = load(files["settings"]); s.get("enabledPlugins", {}).pop(PLUGIN + "@" + MARKET, None); save(files["settings"], s)
    except Exception as e:
        print("settings 处理跳过：", e)
    for d in (os.path.join(PLUG, "marketplaces", MARKET), os.path.join(PLUG, "cache", MARKET)):
        if os.path.exists(d):
            shutil.rmtree(d, ignore_errors=True)
    print("已卸载额度看板插件。备份仍在 %s" % os.path.join(PLUG, "_backup_quota_board"))
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--uninstall", action="store_true")
    a = ap.parse_args()
    sys.exit(uninstall() if a.uninstall else install())
