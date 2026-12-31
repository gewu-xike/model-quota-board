# -*- coding: utf-8 -*-
"""模型额度看板 v4（多模型）：折叠小条 + 展开卡片，每 60 秒自动刷新，单实例。
运行: pythonw dashboard.py [--expanded] [--autostart]
  --autostart  被插件拉起时用：WorkBuddy 退出后看板自己退出
"""
import os, sys, time, threading, datetime, socket, json, subprocess
import tkinter as tk

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import quota_core as q

LOCK_PORT = 51234
POS_FILE = os.path.join(HERE, "widget_pos.json")

try:
    _lock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    _lock.bind(("127.0.0.1", LOCK_PORT))
    _lock.listen(1)
except OSError:
    sys.exit(0)

CFG = q.load_config()
MODELS = q.models_from_config(CFG)
if not MODELS:
    raise SystemExit("缺少 config.json 的 models（或旧写法 model+cap），请照 config.example.json 填好")

BG = "#1b1c22"; CARD = "#23252d"; BORDER = "#32353f"
FG = "#eef1f6"; SUB = "#98a0ac"; TRACK = "#30333d"
GREEN = "#2ecc71"; AMBER = "#f5a623"; RED = "#ef5350"; BLUE = "#6ea8fe"; GREY = "#6b7280"
FONT = "Microsoft YaHei UI"
COMPACT = (204, 40)
EXPAND_W = 392
REFRESH_MS = 60_000

cur = {"res": None}
mode = "compact"
drag = {"x": 0, "y": 0, "moved": False}
topmost = {"on": True}


def expand_h():
    return 58 + 62 * len(MODELS) + 30


def expand_size():
    return (EXPAND_W, expand_h())


root = tk.Tk()
root.overrideredirect(True)
root.attributes("-topmost", True)
root.configure(bg=BG)
root.attributes("-alpha", 0.97)
cv = tk.Canvas(root, bg=BG, highlightthickness=0)
cv.pack(fill="both", expand=True)

sw = root.winfo_screenwidth(); sh = root.winfo_screenheight()

pos = None
try:
    pos = json.load(open(POS_FILE))
except Exception:
    pass
if not pos:
    pos = [sw - COMPACT[0] - 24, sh - 150]
posx, posy = pos[0], pos[1]


def clamp_pos(x, y, w, h):
    x = max(0, min(x, sw - w))
    y = max(0, min(y, sh - h - 40))
    return x, y


def save_pos():
    global posx, posy
    try:
        posx, posy = root.winfo_x(), root.winfo_y()
        json.dump([posx, posy], open(POS_FILE, "w"))
    except Exception:
        pass


def rr(x1, y1, x2, y2, r, fill, outline=None, w=1, tags=None):
    pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2,
           x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
    return cv.create_polygon(pts, smooth=True, fill=fill, outline=outline or fill, width=w, tags=tags)


def status_of(st):
    """return (color, short, long)"""
    ph = st["phase"]
    if ph == "empty":
        return GREY, "—", "暂无记录"
    if ph == "expired":
        return BLUE, "已刷新", "窗口已到期 · 额度回满，下次请求开启新窗口"
    w = st["active"]; pct = w["pct"]
    if ph == "blocked":
        return RED, "已用满", "已用满 · 限流至 " + datetime.datetime.fromtimestamp(w["end"] / 1000).strftime("%m-%d %H:%M")
    if ph == "near":
        return AMBER, "接近上限", "接近上限（≥80%）"
    return GREEN, "正常", "正常"


def score_of(it):
    st = it[1]
    a = st.get("active")
    if a is not None:
        return a["pct"]
    return -1 if st["phase"] == "expired" else -2


def focus_item(res):
    best = None
    for it in res:
        sc = score_of(it)
        if best is None or sc > best[0]:
            best = (sc, it)
    return best[1] if best else None


def draw():
    cv.delete("all")
    res = cur["res"]
    if mode == "compact":
        w, h = COMPACT
        root.geometry("%dx%d+%d+%d" % (w, h, posx, posy))
        cv.config(width=w, height=h)
        rr(1, 1, w - 1, h - 1, 14, CARD, BORDER, w=1)
        if not res:
            cv.create_oval(12, 14, 24, 26, fill=GREY, outline="")
            cv.create_text(32, 20, text="扫描中…", anchor="w", fill=SUB, font=(FONT, 9))
            return
        mi, st, h1, h1n, diag = focus_item(res)
        color, short, _ = status_of(st)
        if diag.get("over_no_429"):
            color = AMBER
        cv.create_oval(13, 14, 25, 26, fill=color, outline="")
        a = st.get("active")
        if st["phase"] == "empty":
            left, right = "—", "暂无"
        elif st["phase"] == "expired":
            left, right = "已刷新", "待请求"
        elif diag.get("over_no_429"):
            left, right = "⚠ 超线", "未见429"
        elif st["phase"] == "blocked":
            left, right = "已用满", "限流中"
        else:
            left = "%.1f%%" % min(a["pct"], 999)
            right = "%s/%s" % (q.fmt_amt(a["used"]).replace(" ", ""), q.fmt_amt(MODELS[mi]["cap"]).replace(" ", ""))
        if len(MODELS) > 1 and MODELS[mi].get("short") and st["phase"] not in ("expired", "empty"):
            left = MODELS[mi]["short"] + " " + left
        if diag.get("msgs") and not left.startswith("⚠"):
            left = "⚠ " + left
        cv.create_text(32, 20, text=left, anchor="w", fill=FG, font=(FONT, 11, "bold"))
        cv.create_text(w - 12, 21, text=right, anchor="e", fill=SUB, font=(FONT, 9))
    else:
        w, h = expand_size()
        root.geometry("%dx%d+%d+%d" % (w, h, posx, posy))
        cv.config(width=w, height=h)
        rr(1, 1, w - 1, h - 1, 16, CARD, BORDER, w=1)
        cv.create_text(20, 24, text="额度看板 · %d 个模型" % len(MODELS), anchor="w", fill=SUB, font=(FONT, 9))
        cv.create_text(w - 46, 24, text="–", anchor="center", fill=SUB, font=(FONT, 13, "bold"), tags=("collapse",))
        cv.create_text(w - 22, 23, text="↻", anchor="center", fill=SUB, font=(FONT, 12), tags=("refresh",))
        cv.tag_bind("collapse", "<Button-1>", lambda e: set_mode("compact"))
        cv.tag_bind("refresh", "<Button-1>", lambda e: do_refresh())
        if not res:
            cv.create_text(20, 70, text="扫描中…", anchor="w", fill=SUB, font=(FONT, 11))
            return
        y = 42
        for it in res:
            mi, st, h1, h1n, diag = it
            m = MODELS[mi]
            color, short, long_txt = status_of(st)
            if diag.get("over_no_429"):
                color, long_txt = AMBER, "已超估算线但未见 429（上限可能设低了）"
            ph = st["phase"]
            a = st.get("active")
            # 第一行：色点 + 名称 …… 百分比 + 已用/上限
            cv.create_oval(21, y + 5, 33, y + 17, fill=color, outline="")
            name = (m.get("short") + " " if m.get("short") else "") + m["label"]
            if len(name) > 26:
                name = name[:25] + "…"
            cv.create_text(40, y + 11, text=name, anchor="w", fill=FG, font=(FONT, 10, "bold"))
            if ph in ("expired", "empty"):
                pct_txt = "已刷新" if ph == "expired" else "—"
                right_txt = ""
            else:
                pct_txt = "%.1f%%" % min(a["pct"], 999)
                right_txt = "%s/%s" % (q.fmt_amt(a["used"]).replace(" ", ""), q.fmt_amt(m["cap"]).replace(" ", ""))
            cv.create_text(w - 20, y + 12, text=right_txt, anchor="e", fill=SUB, font=(FONT, 9))
            cv.create_text(w - 132, y + 12, text=pct_txt, anchor="e", fill=color, font=(FONT, 12, "bold"))
            # 第二行：窗口/状态/近1小时
            if ph in ("expired", "empty"):
                line2 = long_txt if ph == "expired" else "暂无记录"
            else:
                e = datetime.datetime.fromtimestamp(a["end"] / 1000).strftime("%m-%d %H:%M")
                line2 = "到期 %s · %s · 近1h %s · %d次" % (e, long_txt, q.fmt_amt(h1), h1n)
            if len(line2) > 46:
                line2 = line2[:45] + "…"
            cv.create_text(40, y + 30, text=line2, anchor="w", fill=SUB, font=(FONT, 8))
            if diag.get("msgs"):
                wtxt = "⚠ " + "；".join(diag["msgs"])
                if len(wtxt) > 44:
                    wtxt = wtxt[:43] + "…"
                cv.create_text(40, y + 45, text=wtxt, anchor="w", fill=AMBER, font=(FONT, 8))
            y += 62
        cv.create_text(20, h - 16, text="更新 %s · 60秒自动刷新 · 右键菜单" % datetime.datetime.now().strftime("%H:%M:%S"),
                       anchor="w", fill=SUB, font=(FONT, 8))


saved_compact = {}


def set_mode(m):
    global mode, posx, posy
    if m == "expanded":
        saved_compact["pos"] = (posx, posy)
        posx, posy = clamp_pos(posx, posy, *expand_size())
    else:
        if "pos" in saved_compact:
            posx, posy = saved_compact["pos"]
        posx, posy = clamp_pos(posx, posy, *COMPACT)
    mode = m
    draw()


def toggle_mode():
    set_mode("compact" if mode == "expanded" else "expanded")


def do_refresh():
    threading.Thread(target=worker, daemon=True).start()


def wb_alive():
    try:
        out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq WorkBuddy-app.exe", "/NH"],
                             capture_output=True, timeout=10,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
        return b"workbuddy-app.exe" in out.lower()
    except Exception:
        return True


def worker():
    try:
        events, hits = q.scan()
        now = int(time.time() * 1000)
        out = []
        for i, m in enumerate(MODELS):
            ev = q.events_for(events, m["model"])
            st = q.state(ev, now, m["cap"])
            diag = q.diagnostics(events, hits, m["model"], m["cap"], now)
            h1ev = [e for e in ev if now - 3600 * 1000 <= e[0] <= now]
            out.append((i, st, sum(e[1] for e in h1ev), len(h1ev), diag))
        res = out
    except Exception:
        res = None
    cur["res"] = res
    root.after(0, draw)
    if "--autostart" in sys.argv and not wb_alive():
        root.after(400, root.destroy)


# 拖动 / 点击
def on_press(e):
    drag["x"] = e.x_root; drag["y"] = e.y_root; drag["moved"] = False
    drag["wx"] = root.winfo_x(); drag["wy"] = root.winfo_y()


def on_drag(e):
    dx = e.x_root - drag["x"]; dy = e.y_root - drag["y"]
    if abs(dx) > 3 or abs(dy) > 3:
        drag["moved"] = True
    if drag["moved"]:
        global posx, posy
        posx, posy = clamp_pos(drag["wx"] + dx, drag["wy"] + dy, root.winfo_width(), root.winfo_height())
        root.geometry("+%d+%d" % (posx, posy))


def on_release(e):
    if drag["moved"]:
        save_pos()
    else:
        try:
            tags = cv.gettags("current")
        except Exception:
            tags = ()
        if "collapse" in tags or "refresh" in tags:
            return
        toggle_mode()


def menu_popup(e):
    m = tk.Menu(root, tearoff=0)
    m.add_command(label="收起为小块" if mode == "expanded" else "展开详情", command=toggle_mode)
    m.add_command(label="立即刷新", command=do_refresh)
    m.add_command(label="取消置顶" if topmost["on"] else "置顶", command=toggle_top)
    m.add_separator()
    m.add_command(label="退出看板", command=root.destroy)
    m.tk_popup(e.x_root, e.y_root)


def toggle_top():
    topmost["on"] = not topmost["on"]
    root.attributes("-topmost", topmost["on"])


cv.bind("<ButtonPress-1>", on_press)
cv.bind("<B1-Motion>", on_drag)
cv.bind("<ButtonRelease-1>", on_release)
cv.bind("<Button-3>", menu_popup)

if "--expanded" in sys.argv:
    mode = "expanded"
posx, posy = clamp_pos(posx, posy, *((COMPACT if mode == "compact" else expand_size())))

draw()


def loop():
    do_refresh()
    root.after(REFRESH_MS, loop)


loop()
root.mainloop()
