# -*- coding: utf-8 -*-
"""校准 / 自检：用本机历史 429 记录，倒推或验证每个模型的窗口上限。
用法:
  python calibrate.py --model deepseek-v4.1-flash        # 看样本、给建议 cap
  python calibrate.py --check                             # 自检 config.json 里的所有模型
  python calibrate.py --check --model X [--cap N]
  退出码(--check): 0 相符 / 2 不符(任意一个) / 3 全部无样本无法验证 / 1 参数或数据缺失
"""
import argparse, os, sys, statistics, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import quota_core as q


def dedupe_hits(hits):
    uniq = []; seenr = set()
    for hit in hits:
        r = hit[1]
        if r in seenr:
            continue
        seenr.add(r); uniq.append(hit)
    return uniq


def collect_samples(events, hits, model, now):
    """对每个归属该模型的 429 时刻，取“窗口起点→触发”的累计用量。"""
    ev = q.events_for(events, model)
    if not ev:
        return []
    wins = q.windows_from(ev, now)
    out = []
    for hit in dedupe_hits(hits):
        h = hit[0]
        hm = hit[2] if len(hit) > 2 else None
        if hm is not None and hm != model:
            continue
        for w in wins:
            if w["start"] <= h < w["end"]:
                out.append(sum(t for ts, t in ev if w["start"] <= ts <= h))
                break
    if out:
        # 归属不明(None)又明显不相关的 429（< 最大样本 25%）剔除
        mx = max(out)
        out = [x for x in out if x >= 0.25 * mx]
    return out


def check_one(events, hits, model, cap, now):
    """返回退出码: 0 相符 / 2 不符 / 3 无样本"""
    diag = q.diagnostics(events, hits, model, cap, now)
    samples = collect_samples(events, hits, model, now)
    if not samples:
        if diag["over_no_429"]:
            print("自检[%s]：没有可用于对照的 429 样本；但发现——%s" % (model, "；".join(diag["msgs"])))
            print("结论：不符（上限可能设低了）。建议把 cap 调高，或让 AI 按 SKILL 的重校流程处理。")
            return 2
        print("自检[%s]：没有可用的 429 样本，无法验证上限；当前 cap（%s）只是参考值。" % (model, q.fmt_amt(cap)))
        return 3
    med = statistics.median(samples)
    dev = max(abs(s - cap) / cap for s in samples)
    shown = "、".join(q.fmt_amt(s) for s in samples)
    print("自检[%s]：配置 cap=%s；样本 %d 个（触发时累计：%s）；中位数 %s" % (
        model, q.fmt_amt(cap), len(samples), shown, q.fmt_amt(med)))
    if dev > 0.15:
        print("结论：不符（最大偏差 %.0f%%）。建议把 cap 改为 %d（约 %s），或让 AI 按 SKILL 的重校流程处理。" % (
            dev * 100, int(round(med)), q.fmt_amt(med)))
        for m in diag["msgs"]:
            print("  · " + m)
        return 2
    for m in diag["msgs"]:
        print("  · " + m)
    if len(samples) >= 2 and (max(samples) - min(samples)) / med > 0.30:
        print("结论：与配置大致相符，但各样本互相差太多（>30%）——可能不是简单 token 计数或额度变过，别太当真。")
        return 0
    print("结论：与配置相符（偏差 %.0f%% 以内）。" % (dev * 100))
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model")
    ap.add_argument("--cap", type=int)
    ap.add_argument("--projects-dir")
    ap.add_argument("--check", action="store_true", help="自检模式：与 config 里的 cap 对比")
    a = ap.parse_args()
    cfg = q.load_config()
    events, hits = q.scan(a.projects_dir)
    now = int(time.time() * 1000)

    if a.check:
        if a.model:
            cap = a.cap
            if not cap:
                for m in q.models_from_config(cfg):
                    if m["model"] == a.model:
                        cap = m["cap"]; break
            if not cap:
                print("自检需要 cap：--cap 传入或在 config.json 里配好。"); sys.exit(1)
            items = [{"model": a.model, "cap": cap}]
        else:
            items = q.models_from_config(cfg)
            if not items:
                print("config.json 里没有配置模型。"); sys.exit(1)
        codes = []
        for i, it in enumerate(items):
            if i:
                print()
            codes.append(check_one(events, hits, it["model"], it["cap"], now))
        if 2 in codes:
            sys.exit(2)
        if 3 in codes and all(c == 3 for c in codes):
            sys.exit(3)
        sys.exit(0)

    # ---- 校准建议 ----
    model = a.model or (q.models_from_config(cfg)[0]["model"] if q.models_from_config(cfg) else None)
    uniq = dedupe_hits(hits)
    if not uniq:
        print("本机记录里没找到 429 行（\"429 您的使用量已超出频率限制…\"）。")
        print("没有触发记录就无法反推上限：先按 config 里某个参考值用着，等触发一次再来跑本脚本。")
        return
    print("找到 %d 条不同的 429 重置记录。\n" % len(uniq))
    if not model:
        print("没指定 --model 且 config 里也没模型。用 cli.py --list 看模型名，再 --model 传入。")
        return
    if not q.events_for(events, model):
        print("模型 %s 没有用量记录；用 cli.py --list 看看模型名。" % model)
        return
    ev = q.events_for(events, model)
    wins = q.windows_from(ev, now)
    for hit in uniq:
        h = hit[0]
        hm = hit[2] if len(hit) > 2 else None
        if hm is not None and hm != model:
            continue
        for w in wins:
            if w["start"] <= h < w["end"]:
                s = sum(t for ts, t in ev if w["start"] <= ts <= h)
                print("触发 %s：该模型窗口起点 %s → 触发，累计 %s（窗口总用量 %s）" % (
                    q.fmt_ts(h, "%m-%d %H:%M"), q.fmt_ts(w["start"], "%m-%d %H:%M"),
                    q.fmt_amt(s), q.fmt_amt(w["used"])))
                break
    samples = collect_samples(events, hits, model, now)
    if samples:
        med = statistics.median(samples)
        print("\n样本 %d 个，中位数 %s → 可把 config.json 里该模型的 cap 设为 %d 先试（经验值，不是官方数）。" % (
            len(samples), q.fmt_amt(med), int(round(med))))
        if len(samples) >= 2 and (max(samples) - min(samples)) / med > 0.30:
            print("注意：样本差得较多（>30%），说明这个模型不是简单 token 计数（或额度变过），估计会不准。")


if __name__ == "__main__":
    main()
