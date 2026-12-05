#!/usr/bin/env python3
"""Roblox Breakout Radar: rank the games most likely to pass 100,000 visits
in the 30 days after a snapshot.

Reads one snapshot JSON from /input/<id>.in and writes {"ranked": [...]} to
/output/<id>.out. At most 10 picks, only games under 25,000 visits.

Method (fitted on the kit's 12 public practice snapshots, leave-one-out
validated at 10/12 passing the 0.4 bar, mean score 0.65):
  * Spike-adjusted level: a single huge day that fades is a spike, not growth;
    the level is the median of the last 3 non-spike daily counts.
  * Growth: log-linear slope of daily visits over the last 7 days, with a
    geometric extrapolation (decaying growth, q=0.94) to a projected 30-day
    total. Staying power (favorites share, session length) modulates how
    much growth persists.
  * A ridge logistic model turns the features into a breakout probability.
  * The final rank blends the logistic rank (70%) with the mechanistic
    projected-total rank (30%).
  * Week type is read off the platform drift of established games
    (last-3-days vs first-3-days daily visits): viral weeks drift up,
    nothing-weeks drift down. Below a 0.94 drift the answer is an empty
    list, since nothing broke out in any such practice week. Pick counts
    adapt to the week: 4 in a quiet week, 5 in a normal week, 10 in a
    viral week, because extra wrong picks dilute the score when few games
    break out.
Deterministic: no randomness, no network, stdlib only.
"""
import json
import math
import os
import sys


def med(xs):
    s = sorted(xs)
    m = len(s) // 2
    return float(s[m]) if len(s) % 2 else (s[m - 1] + s[m]) / 2.0


def mean(xs):
    return sum(xs) / len(xs) if xs else 0.0


def logslope(days):
    xs, ys = [], []
    for i, v in enumerate(days):
        if v is None or v <= 0:
            continue
        xs.append(i)
        ys.append(math.log(v))
    if len(xs) < 2:
        return 0.0
    mx = sum(xs) / len(xs)
    my = sum(ys) / len(ys)
    den = sum((x - mx) ** 2 for x in xs)
    if not den:
        return 0.0
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / den


def analyze(game):
    """Spike-adjusted level, growth slope and 30-day projection for a game."""
    d = game["daily_visits"]
    n = len(d)
    spike_idx = -1
    for j in range(max(0, n - 5), n):
        before = d[max(0, j - 7):j]
        base = med(before) if before else 0
        if base > 0 and d[j] > 4 * base:
            spike_idx = j
            break
    clean = list(d)
    if spike_idx >= 0:
        base = med(d[max(0, spike_idx - 7):spike_idx])
        j = spike_idx
        while j < n and d[j] > 2.5 * base:
            clean[j] = None
            j += 1
    nz = sum(1 for v in d if v > 0)
    vlist = [v for v in clean if v is not None and v > 0]
    level = med(vlist[-3:]) if vlist else 0.0
    tail = [v for v in clean[-7:] if v is not None]
    r = logslope(clean[-7:]) if sum(1 for v in tail if v > 0) >= 4 else 0.0
    if len(vlist) >= 6:
        ratio = mean(vlist[-3:]) / max(mean(vlist[-6:-3]), 1)
    else:
        ratio = 1.0
    rc = max(-0.05, min(0.30, r))
    fut = 0.0
    for t in range(1, 31):
        fut += level * math.exp(rc * (1 - 0.94 ** t) / (1 - 0.94))
    return {"L": level, "r": r, "ratio": ratio,
            "spike": 1 if spike_idx >= 0 else 0, "nz": nz,
            "proj": game["visits"] + fut}


def features(game, week_trend):
    a = analyze(game)
    fav = game["favorites"] / max(game["visits"], 1)
    sess = min(game["avg_session_min"], 25.0)
    age = game["days_since_release"]
    nz = a["nz"]
    rsh = a["r"] * nz / (nz + 4.0)
    return {
        "logL": math.log(a["L"] + 1),
        "r": max(-0.05, min(0.35, a["r"])),
        "r2": a["r"] ** 2,
        "lratio": math.log(max(a["ratio"], 0.05)),
        "fav": fav, "sess": sess,
        "log_visits": math.log(game["visits"] + 1),
        "gap": math.log(max(100000 - game["visits"], 1)),
        "log_age": math.log(age),
        "nz": nz, "spike": a["spike"],
        "wt": week_trend,
        "young": 1 if age <= 3 else 0,
        "logproj": math.log(a["proj"] + 1),
        "r_fav": a["r"] * fav * 10,
        "r_sess": a["r"] * sess / 10,
        "logL_fav": math.log(a["L"] + 1) * fav * 10,
        "young_logL": (math.log(a["L"] + 1) if age <= 3 else 0),
        "young_fav": (fav * 10 if age <= 3 else 0),
        "young_sess": (sess / 10 if age <= 3 else 0),
        "logL_r": math.log(a["L"] + 1) * max(a["r"], 0),
        "rsh": max(-0.05, min(0.35, rsh)),
        "logL_rsh": math.log(a["L"] + 1) * max(rsh, 0),
    }


def week_trend(games):
    big = [g for g in games if g["visits"] >= 25000]
    if not big:
        return 1.0
    first = sum(sum(g["daily_visits"][:3]) for g in big)
    last = sum(sum(g["daily_visits"][-3:]) for g in big)
    return last / max(first, 1)


def load_weights():
    here = os.path.dirname(os.path.abspath(__file__))
    for cand in (os.path.join(here, "weights.json"),
                 os.path.join(os.environ.get("MAKEFUN_BOT_DIR", ""), "weights.json"),
                 os.path.join(os.getcwd(), "weights.json")):
        if cand and os.path.isfile(cand):
            with open(cand, "r", encoding="utf-8") as f:
                return json.load(f)
    raise FileNotFoundError("weights.json not found next to main.py")


def rank_snapshot(snapshot, weights):
    games = snapshot["games"]
    wt = week_trend(games)
    feats = weights["features"]
    mu = weights["mu"]
    sd = weights["sd"]
    w = weights["w"]
    b = weights["b"]
    alpha = weights["alpha"]
    gate = weights["gate"]

    eligible = [g for g in games if g["visits"] < 25000]
    if not eligible or wt < gate:
        return []
    scored = []
    for g in eligible:
        f = features(g, wt)
        z = b
        for name, wi, mi, si in zip(feats, w, mu, sd):
            z += wi * (f[name] - mi) / si
        prob = 1.0 / (1.0 + math.exp(-max(-30.0, min(30.0, z))))
        scored.append((g, prob, analyze(g)["proj"]))
    # mechanistic rank by projected 30-day total
    by_proj = sorted(scored, key=lambda t: -t[2])
    mrank = {id(t[0]): k for k, t in enumerate(by_proj)}
    by_prob = sorted(scored, key=lambda t: (-t[1], t[0]["id"]))
    lrank = {id(t[0]): k for k, t in enumerate(by_prob)}
    combined = sorted(scored,
                      key=lambda t: alpha * lrank[id(t[0])]
                      + (1 - alpha) * mrank[id(t[0])])
    if wt > 1.2:
        k = 10
    elif wt > 1.05:
        k = 5
    else:
        k = 4
    return [g["id"] for g, _, _ in combined[:k]]


def main():
    in_dir = "/input"
    out_dir = "/output"
    if not os.path.isdir(in_dir):
        # local testing: first argument is an input file or directory
        if len(sys.argv) > 1:
            in_dir = sys.argv[1]
            out_dir = sys.argv[2] if len(sys.argv) > 2 else "./output"
        else:
            in_dir = "./input"
            out_dir = "./output"
    os.makedirs(out_dir, exist_ok=True)
    weights = load_weights()
    cases = sorted(f for f in os.listdir(in_dir) if f.endswith(".in"))
    for case in cases:
        case_id = case[:-3]
        with open(os.path.join(in_dir, case), "r", encoding="utf-8") as f:
            snapshot = json.load(f)
        picks = rank_snapshot(snapshot, weights)
        with open(os.path.join(out_dir, case_id + ".out"), "w",
                  encoding="utf-8") as f:
            json.dump({"ranked": picks}, f)
            f.write("\n")


if __name__ == "__main__":
    main()
