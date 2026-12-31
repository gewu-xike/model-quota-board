# -*- coding: utf-8 -*-
"""quota_core — 读本机 WorkBuddy 会话记录，粗估某个模型的额度窗口。

设计原则：
- 不写死任何路径、模型、额度；全部来自参数或 config.json。
- 只读。不联网，不上传，不改任何 WorkBuddy 文件。
"""
import os, re, json, datetime

DAY = 24 * 3600 * 1000
HERE = os.path.dirname(os.path.abspath(__file__))


def default_projects_dir():
    """WorkBuddy 会话记录目录；可用环境变量 WORKBUDDY_PROJECTS_DIR 覆盖。"""
    return os.environ.get("WORKBUDDY_PROJECTS_DIR") or os.path.join(
        os.path.expanduser("~"), ".workbuddy", "projects")


def load_config(path=None):
    """读 config.json（优先）或 config.example.json；返回 dict。"""
    path = path or os.path.join(HERE, "config.json")
    for p in (path, os.path.join(HERE, "config.example.json")):
        if os.path.exists(p):
            try:
                return json.load(io_open(p))
            except Exception:
                pass
    return {}


def io_open(p):
    import io
    return io.open(p, "r", encoding="utf-8")


UTC8 = datetime.timezone(datetime.timedelta(hours=8))


def models_from_config(cfg):
    """把 config 里的目标模型统一成列表: [{'model','label','cap','short'}]。
    兼容两种写法：
      多模型: {"models": [{"model":"...","label":"...","cap":N,"short":"DS"}, ...]}
      单模型(旧): {"model":"...", "label":"...", "cap":N}
    """
    out = []
    ms = cfg.get("models")
    if isinstance(ms, list):
        for m in ms:
            if isinstance(m, dict) and m.get("model") and m.get("cap"):
                out.append({"model": m["model"], "label": m.get("label") or m["model"],
                            "cap": int(m["cap"]), "short": m.get("short") or ""})
    if not out and cfg.get("model") and cfg.get("cap"):
        out.append({"model": cfg["model"], "label": cfg.get("label") or cfg["model"],
                    "cap": int(cfg["cap"]), "short": cfg.get("short") or ""})
    return out


def to_ms(s):
    """把 429 文本里的 "YYYY-MM-DD HH:MM:SS"（UTC+8）转成毫秒时间戳。"""
    dt = datetime.datetime.strptime(s, "%Y-%m-%d %H:%M:%S").replace(tzinfo=UTC8)
    return int(dt.timestamp() * 1000)


_re_ts = re.compile(r'"timestamp":(\d{13})')
_re_model = re.compile(r'"requestModelId":"([^"]+)"')
_re_in = re.compile(r'"input_tokens":(\d+)')
_re_out = re.compile(r'"output_tokens":(\d+)')
_re_cache = re.compile(r'"cache_read_input_tokens":(\d+)')
_re_usage = re.compile(r'"usage":\{[^{}]*"input_tokens":(\d+)[^{}]*\}')
_re_reset = re.compile(r'将在 (\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})')
_re_hit = re.compile(r'"type":\s*"output_text",\s*"text":\s*"429 您的使用量已超出频率限制')


def scan(projects_dir=None):
    """扫全部 jsonl。返回 (events, hits)。
    events: [(ts, model, in_tokens, out_tokens, cache)]（按时间排序）
    hits:   [(触发时刻, 重置时刻, 模型名或 None)]（去重）
            429 报错文本本身不写模型；这里按“它所在会话文件里、触发前最后一次请求的
            requestModelId”来归属（推断不出来就是 None）。
    注意：只取 message 级 snake_case 的 usage；camelCase 那个是工具调用级，别用。
    """
    root = projects_dir or default_projects_dir()
    events, raw_hits, seen = [], [], set()
    if not os.path.isdir(root):
        return events, raw_hits
    for dp, dn, fn in os.walk(root):
        for n in fn:
            if not n.endswith(".jsonl"):
                continue
            p = os.path.join(dp, n)
            file_seq = []          # 本文件内的 (ts, model)，用来给 429 归属模型
            try:
                with open(p, "r", encoding="utf-8", errors="ignore") as f:
                    for line in f:
                        if _re_hit.search(line):
                            m = _re_reset.search(line); t = _re_ts.search(line)
                            if m and t:
                                k = (int(t.group(1)), to_ms(m.group(1)))
                                if k not in seen:
                                    seen.add(k)
                                    raw_hits.append((k[0], k[1], file_seq))
                            continue
                        if '"usage"' not in line or '"input_tokens"' not in line:
                            continue
                        t = _re_ts.search(line); md = _re_model.search(line)
                        if not t or not md:
                            continue
                        um = _re_usage.search(line)
                        if not um:
                            continue
                        body = um.group(0)
                        mi = _re_in.search(body); mo = _re_out.search(body); mc = _re_cache.search(body)
                        if not mi or not mo:
                            continue
                        k = (int(t.group(1)), int(mi.group(1)), int(mo.group(1)))
                        if k in seen:
                            continue
                        seen.add(k)
                        file_seq.append((k[0], md.group(1)))
                        events.append((k[0], md.group(1), k[1], k[2], int(mc.group(1)) if mc else 0))
            except Exception:
                continue
    hits = []
    for h, r, seq in raw_hits:
        mm, best = None, None
        for ts, mdl in seq:
            if ts <= h and (best is None or ts >= best):
                best, mm = ts, mdl
        hits.append((h, r, mm))
    events.sort(); hits.sort(key=lambda x: (x[0], x[1]))
    return events, hits


def events_for(events, model):
    """抽出某模型的 (ts, total_tokens)。total = input + output。"""
    return [(e[0], e[2] + e[3]) for e in events if e[1] == model]


def windows_from(model_events, now):
    """窗口规则：每个窗口从窗口内第一次请求起算 24h；窗口结束后下一个请求开新窗口。
    返回 [{'start','end','used','n'}]（窗口边界只由请求时刻决定，与 cap 无关）。"""
    ev = [e for e in model_events if e[0] <= now]
    wins = []; i = 0; n = len(ev)
    while i < n:
        ws = ev[i][0]; we = ws + DAY; tot = 0; j = i
        while j < n and ev[j][0] < we:
            tot += ev[j][1]
            j += 1
        wins.append({"start": ws, "end": we, "used": tot, "n": j - i})
        i = j
    return wins


def state(model_events, now, cap):
    """当前状态：phase = normal | near | blocked | expired | empty，附 active/last 窗口。"""
    wins = windows_from(model_events, now)
    if not wins:
        return {"phase": "empty"}
    active = None
    for w in wins:
        if w["start"] <= now < w["end"]:
            active = w
            break
    if active is None:
        return {"phase": "expired", "last": wins[-1]}
    # 触发点：窗口内累计首次达到 cap 的时刻
    active["hit"] = None
    acc = 0
    for ts, tok in model_events:
        if ts < active["start"] or ts > now:
            continue
        acc += tok
        if acc >= cap:
            active["hit"] = ts
            break
    pct = active["used"] / cap * 100 if cap else 0
    if active["hit"] is not None:
        phase = "blocked"
    elif pct >= 80:
        phase = "near"
    else:
        phase = "normal"
    active["pct"] = pct
    return {"phase": phase, "active": active}



def _hit_usage(ev, wins, h, cap):
    """给定一个 429 时刻 h，找该模型包含它的窗口，返回 (窗口, 窗口起点到 h 的累计用量)。"""
    for w in wins:
        if w["start"] <= h < w["end"]:
            used = sum(t for ts, t in ev if w["start"] <= ts <= h)
            return w, used
    return None, None


def diagnostics(events, hits, model, cap, now):
    """对照“真实 429 记录”和“配置的 cap”，找出两种不吻合：
      hit_low      有 429，但触发时该模型只到估算线的 <85%（上限可能设高了 / 规则变了）
      over_no_429  当前（或最近）窗口已超估算线 >105%，却没有任何 429（上限可能设低了）
    返回 dict: {hit_low, over_no_429, msgs:[中文提示...]}
    429 的归属：优先用 scan() 推断的模型名（None 时，若该模型当时用量 < 30% cap 就忽略）。
    """
    out = {"hit_low": False, "over_no_429": False, "msgs": []}
    ev = events_for(events, model)
    if not ev or not cap:
        return out
    wins = windows_from(ev, now)
    seen = set()
    hit_times = []
    for hit in hits:
        h, r = hit[0], hit[1]
        hm = hit[2] if len(hit) > 2 else None
        if h in seen:
            continue
        seen.add(h)
        if hm is not None and hm != model:
            continue
        w, used = _hit_usage(ev, wins, h, cap)
        if w is None:
            continue
        ratio = used / cap
        if hm is None and ratio < 0.30:   # 归属不详时，用用量兜底排除别的模型
            continue
        hit_times.append(h)
        if ratio < 0.85:
            out["hit_low"] = True
            out["msgs"].append("有 429 时该模型只用到估算线 %.0f%%（上限可能估高了）" % (ratio * 100))
    st = state(ev, now, cap)
    w = st.get("active") or st.get("last")
    if w and w["used"] > cap * 1.05:
        in_win = [h for h in seen if w["start"] <= h < w["end"]]
        if not in_win:
            out["over_no_429"] = True
            out["msgs"].append("本窗口已超估算线 %.0f%% 但没见到 429（上限可能设低了）" % (w["used"] / cap * 100))
    # 去重
    out["msgs"] = list(dict.fromkeys(out["msgs"]))
    return out


def fmt_amt(tokens):
    """把 token 数格式化成人读的：>=1亿 用“亿”，>=1万 用“万”。"""
    tokens = float(tokens)
    if tokens >= 1e8:
        return "%.2f 亿" % (tokens / 1e8)
    if tokens >= 1e4:
        return "%.0f 万" % (tokens / 1e4)
    return "%.0f" % tokens


def fmt_ts(ts, fmt="%Y-%m-%d %H:%M:%S"):
    return datetime.datetime.fromtimestamp(ts / 1000).strftime(fmt)


def models_summary(events, days=30, now=None):
    """近 N 天各模型用量汇总，帮用户挑目标模型。"""
    now = now or int(datetime.datetime.now().timestamp() * 1000)
    since = now - days * DAY
    agg = {}
    for ts, model, i, o, c in events:
        if ts < since:
            continue
        a = agg.setdefault(model, [0, 0])
        a[0] += i + o; a[1] += 1
    return sorted(((k, v[0], v[1]) for k, v in agg.items()), key=lambda x: -x[1])
