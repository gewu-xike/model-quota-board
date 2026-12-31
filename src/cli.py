# -*- coding: utf-8 -*-
"""命令行查看当前模型的额度估算（支持 config 里配置多个模型）。
用法:
  python cli.py                # 逐个显示 config 里的 models
  python cli.py --list         # 列出近 30 天用过的模型（帮你挑 model 名）
  python cli.py --model X --cap N
  python cli.py --at "YYYY-MM-DD HH:MM:SS"   # 回算历史某刻
"""
import argparse, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import quota_core as q


def show_one(events, hits, m, now):
    model, cap, label = m["model"], m["cap"], m["label"]
    ev = q.events_for(events, model)
    st = q.state(ev, now, cap)
    ph = st["phase"]
    diag = q.diagnostics(events, hits, model, cap, now)
    print("== %s 额度粗估（参考上限 %.2f 亿 / 窗口）==" % (label, cap / 1e8))
    print("统计时间 : %s" % q.fmt_ts(now))
    if ph == "empty":
        print("没有该模型的使用记录：检查 model 名（用 --list 看看）或记录目录。")
        return
    if ph == "expired":
        lw = st["last"]
        print("状态     : 窗口已到期，额度已重置；下一次请求将开启新窗口")
        print("上个窗口 : %s → %s，用了 %.3f 亿" % (
            q.fmt_ts(lw["start"], "%m-%d %H:%M"), q.fmt_ts(lw["end"], "%m-%d %H:%M"), lw["used"] / 1e8))
        for m2 in diag["msgs"]:
            print("⚠ 提示   : " + m2)
        return
    w = st["active"]
    print("窗口起点 : %s（本窗口第一次请求）" % q.fmt_ts(w["start"]))
    print("到期重置 : %s" % q.fmt_ts(w["end"]))
    print("已用     : %.3f 亿（%.1f%%，%d 次请求）" % (w["used"] / 1e8, w["pct"], w["n"]))
    print("估计剩余 : %.3f 亿" % (max(cap - w["used"], 0) / 1e8))
    h1 = sum(t for ts, t in ev if now - 3600 * 1000 <= ts <= now)
    print("近1小时  : %.3f 亿" % (h1 / 1e8))
    if ph == "blocked":
        if diag.get("over_no_429"):
            print("状态     : 已超估算线但没查到 429 记录（上限可能设低了，不一定真被限）")
        else:
            print("状态     : 已用满，限流中，预计 %s 解锁" % q.fmt_ts(w["end"]))
    elif ph == "near":
        print("状态     : 接近估算线（>80%）")
    else:
        print("状态     : 正常")
    for m2 in diag["msgs"]:
        print("⚠ 提示   : " + m2)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model"); ap.add_argument("--cap", type=int)
    ap.add_argument("--at"); ap.add_argument("--list", action="store_true")
    ap.add_argument("--projects-dir")
    a = ap.parse_args()
    cfg = q.load_config()
    events, hits = q.scan(a.projects_dir)
    now = int(time.time() * 1000)
    if a.at:
        now = q.to_ms(a.at)

    if a.list:
        print("近 30 天用过的模型（用量 / 请求数）:")
        for m, tok, n in q.models_summary(events, 30)[:25]:
            print("  %-28s %8.2f 亿  %5d 次" % (m, tok / 1e8, n))
        print("\n把要看的模型名填进 config.json 的 models[].model，或 --model 传入。")
        return

    if a.model:
        cap = a.cap
        if not cap:
            for m in q.models_from_config(cfg):
                if m["model"] == a.model:
                    cap = m["cap"]; break
        if not cap:
            print("--model 需要同时给 --cap（或该模型已在 config.json 里配了 cap）。"); sys.exit(1)
        items = [{"model": a.model, "label": a.model, "cap": cap}]
    else:
        items = q.models_from_config(cfg)
        if not items:
            print("config.json 里没有配置模型：请照 config.example.json 填 models，或用 --model/--cap。")
            sys.exit(1)

    for i, it in enumerate(items):
        if i:
            print()
        show_one(events, hits, it, now)
    if hits:
        seenr = set(); uniq = []
        for hit in hits:
            if hit[1] in seenr: continue
            seenr.add(hit[1]); uniq.append(hit)
        print("\n历史 429 : " + "；".join("%s→%s" % (q.fmt_ts(x[0], "%m-%d %H:%M"), q.fmt_ts(x[1], "%m-%d %H:%M")) for x in uniq[-4:]) + "（模型按会话推断）")


if __name__ == "__main__":
    main()
