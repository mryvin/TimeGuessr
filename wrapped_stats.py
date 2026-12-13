"""Stats engine for the Wrapped (Awards) page.

Everything here is pure pandas: load the round-level data once, keep only
days both players played, then `period_stats()` turns any date range (a
month or a year) into one dict of slide-ready numbers. Sections that need
data a period doesn't have (round details before Oct 2025, community data
before Jul 2026) come back as None so the page can skip their slides.
"""
import numpy as np
import pandas as pd

PLAYERS = ("Michael", "Sarah")
# Short key -> column stem used in the day table
CATS = (("Total", "Total"), ("Geography", "Geo"), ("Time", "Time"))
SCORE_STEMS = ["Geography Score", "Geography Score (Min)", "Geography Score (Max)",
               "Time Score", "Time Score (Min)", "Time Score (Max)",
               "Round Score", "Total Score"]
NEW_SCORING_START = pd.Timestamp("2026-10-19")
FAR_MISS_M = 5_000_000  # "Lost at Sea" threshold: 5,000 km


def _num(s):
    if s.dtype == object:
        s = s.astype(str).str.replace(",", "")
    return pd.to_numeric(s, errors="coerce")


# --------------------------------------------------------------------------
# Loading
# --------------------------------------------------------------------------
def load_rounds(path="./Data/Timeguessr_Stats.csv", system="Real"):
    """Round-level rows for days BOTH players played (solo days dropped),
    with unified per-round Geo / Time / Round scores per player."""
    d = pd.read_csv(path)
    d["Date"] = pd.to_datetime(d["Date"], errors="coerce")
    d = d.dropna(subset=["Date"]).sort_values(["Date", "Timeguessr Round"]).reset_index(drop=True)

    if system in ("Old", "New"):
        # Same re-scoring rule as the Daily page: every score column becomes
        # its (Old)/(New) version; community values only survive on days that
        # were really played under that system.
        for p in PLAYERS:
            for stem in SCORE_STEMS:
                alt = f"{p} {stem} ({system})"
                d[f"{p} {stem}"] = d[alt] if alt in d.columns else np.nan
        in_sys = (d["Date"] < NEW_SCORING_START) if system == "Old" else (d["Date"] >= NEW_SCORING_START)
        for c in ("Community Round Score", "Community Average", "Michael Percentile", "Sarah Percentile"):
            if c in d.columns:
                d[c] = d[c].where(in_sys)

    for c in ("Year", "Community Average", "Michael Percentile", "Sarah Percentile"):
        if c in d.columns:
            d[c] = _num(d[c])

    for p in PLAYERS:
        for stem in SCORE_STEMS + ["Geography Distance", "Time Guessed", "Time Distance"]:
            col = f"{p} {stem}"
            d[col] = _num(d[col]) if col in d.columns else np.nan
        for cat, short in (("Geography", "Geo"), ("Time", "Time")):
            exact = d[f"{p} {cat} Score"]
            lo, hi = d[f"{p} {cat} Score (Min)"], d[f"{p} {cat} Score (Max)"]
            d[f"{p} {short}"] = exact.fillna((lo + hi) / 2)
            d[f"{p} {short} Perfect"] = (exact == 5000) | ((lo == 5000) & (hi == 5000))
        d[f"{p} Round"] = d[f"{p} Round Score"].fillna(d[f"{p} Geo"] + d[f"{p} Time"])
        # Fill gaps where a guess and the actual year are both known
        calc = (d[f"{p} Time Guessed"] - d["Year"]).abs()
        d[f"{p} Time Distance"] = d[f"{p} Time Distance"].fillna(calc)

    tot = d.groupby("Date")[[f"{p} Total Score" for p in PLAYERS]].transform("first")
    shared = (tot["Michael Total Score"] > 0) & (tot["Sarah Total Score"] > 0)
    return d[shared].copy()


def build_days(rounds):
    """One row per shared day: totals, geo/time sums, diffs, community."""
    g = rounds.groupby("Date")
    days = pd.DataFrame(index=g.size().index)
    for p in PLAYERS:
        days[f"{p} Total"] = g[f"{p} Total Score"].first()
        days[f"{p} Geo"] = g[f"{p} Geo"].sum(min_count=1)
        days[f"{p} Time"] = g[f"{p} Time"].sum(min_count=1)
        days[f"{p} Percentile"] = g[f"{p} Percentile"].first() if f"{p} Percentile" in rounds else np.nan
    days["Community Average"] = g["Community Average"].first() if "Community Average" in rounds else np.nan
    # A day is "detailed" when every round has a place and both players' round scores
    det = rounds.assign(_ok=rounds["Country"].notna() & rounds["Michael Round Score"].notna()
                        & rounds["Sarah Round Score"].notna())
    days["Detailed"] = det.groupby("Date")["_ok"].all()
    for _, short in CATS:
        days[f"{short} Diff"] = days[f"Michael {short}"] - days[f"Sarah {short}"]
    return days.reset_index()


# --------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------
def winner_of(diff):
    if pd.isna(diff) or diff == 0:
        return "Tie"
    return "Michael" if diff > 0 else "Sarah"


def compare(m, s, higher_wins=True):
    """Which player 'wins' a superlative value."""
    if m is None or s is None or pd.isna(m) or pd.isna(s) or m == s:
        return "Tie"
    return "Michael" if (m > s) == higher_wins else "Sarah"


def longest_streak(flags):
    best = cur = 0
    for f in flags:
        cur = cur + 1 if f else 0
        best = max(best, cur)
    return best


def lead_changes(cum):
    signs = [np.sign(x) for x in cum if x != 0]
    return sum(1 for a, b in zip(signs, signs[1:]) if a != b)


def place_label(row):
    parts = [row.get("City"), row.get("Country")]
    parts = [str(x) for x in parts if isinstance(x, str) and x.strip()]
    return ", ".join(parts) if parts else "Unknown"


def round_ref(row, extra=None):
    out = {"date": row["Date"], "round": int(row["Timeguessr Round"]), "place": place_label(row),
           "country": row.get("Country"), "year": None if pd.isna(row.get("Year")) else int(row["Year"])}
    if extra:
        out.update(extra)
    return out


def period_bounds(kind, key):
    """kind 'month' -> key is a pd.Period('YYYY-MM'); 'year' -> int."""
    if kind == "month":
        return key.start_time.normalize(), key.end_time.normalize()
    return pd.Timestamp(year=key, month=1, day=1), pd.Timestamp(year=key, month=12, day=31)


# --------------------------------------------------------------------------
# Period tables (for ranking months / years against each other)
# --------------------------------------------------------------------------
def period_table(days, freq):
    key = days["Date"].dt.to_period(freq)
    agg = {f"{p} {short}": "mean" for p in PLAYERS for _, short in CATS}
    t = days.groupby(key).agg(agg)
    t["Days"] = days.groupby(key).size()
    return t


def _rank(series, value):
    s = series.dropna()
    if pd.isna(value) or s.empty:
        return None
    return int((s > value).sum()) + 1, len(s)


# --------------------------------------------------------------------------
# Section builders
# --------------------------------------------------------------------------
def _verdict(pdays):
    m, s = pdays["Michael Total"].sum(), pdays["Sarah Total"].sum()
    w = pdays["Total Diff"].apply(winner_of)
    return {"winner": winner_of(m - s), "m_total": m, "s_total": s, "margin": abs(m - s),
            "m_days": int((w == "Michael").sum()), "s_days": int((w == "Sarah").sum()),
            "ties": int((w == "Tie").sum()),
            "m_avg": pdays["Michael Total"].mean(), "s_avg": pdays["Sarah Total"].mean()}


def _scores(pdays, days, kind, key):
    freq = "M" if kind == "month" else "Y"
    table = period_table(days, freq)
    pkey = key if kind == "month" else pd.Period(str(key), "Y")
    prev_key = pkey - 1
    out = []
    for name, short in CATS:
        row = {"cat": name}
        for p in PLAYERS:
            col = f"{p} {short}"
            avg = pdays[col].mean()
            row[f"{p[0].lower()}_avg"] = avg
            row[f"{p[0].lower()}_rank"] = _rank(table[col], avg) if len(table) > 1 else None
            prev = table[col].get(prev_key, np.nan) if prev_key in table.index else np.nan
            row[f"{p[0].lower()}_delta"] = None if pd.isna(prev) or pd.isna(avg) else avg - prev
        row["winner"] = compare(row["m_avg"], row["s_avg"])
        out.append(row)
    return {"rows": out, "n_periods": len(table), "prev_label": prev_key.strftime("%B" if kind == "month" else "%Y")}


def _wins(pdays):
    rows = []
    for name, short in CATS:
        w = pdays[f"{short} Diff"].apply(winner_of)
        if pdays[f"{short} Diff"].isna().all():
            continue
        rows.append({"cat": name,
                     "m": int((w == "Michael").sum()), "s": int((w == "Sarah").sum()), "t": int((w == "Tie").sum()),
                     "m_streak": longest_streak(w == "Michael"), "s_streak": longest_streak(w == "Sarah")})
    return rows


def _race(pdays):
    diffs = pdays["Total Diff"].fillna(0)
    cum = diffs.cumsum()
    i = diffs.abs().idxmax()
    return {"dates": list(pdays["Date"]), "cum": list(cum), "lead_changes": lead_changes(list(cum)),
            "swing": {"date": pdays.loc[i, "Date"], "margin": abs(diffs[i]), "winner": winner_of(diffs[i])},
            "final": cum.iloc[-1] if len(cum) else 0}


def _big_days(pdays):
    out = {}
    for p in PLAYERS:
        col = f"{p} Total"
        bi, wi = pdays[col].idxmax(), pdays[col].idxmin()
        out[p] = {"best": (pdays.loc[bi, col], pdays.loc[bi, "Date"]),
                  "worst": (pdays.loc[wi, col], pdays.loc[wi, "Date"])}
    margin = pdays["Total Diff"].abs()
    decided = pdays[pdays["Total Diff"] != 0]
    li = margin.idxmax()
    out["largest"] = {"winner": winner_of(pdays.loc[li, "Total Diff"]), "margin": margin[li], "date": pdays.loc[li, "Date"]}
    if not decided.empty:
        ti = decided["Total Diff"].abs().idxmin()
        out["tightest"] = {"winner": winner_of(decided.loc[ti, "Total Diff"]),
                           "margin": abs(decided.loc[ti, "Total Diff"]), "date": decided.loc[ti, "Date"]}
    return out


def _moments(prounds):
    r = prounds.dropna(subset=["Michael Round Score", "Sarah Round Score", "Country"])
    if r.empty:
        return None
    r = r.assign(_comb=r["Michael Round"] + r["Sarah Round"], _swing=(r["Michael Round"] - r["Sarah Round"]))
    out = {}
    best = []
    for p in PLAYERS:
        i = r[f"{p} Round"].idxmax()
        best.append((r.loc[i, f"{p} Round"], p, i))
    sc, p, i = max(best)
    out["best_round"] = round_ref(r.loc[i], {"player": p, "score": sc})
    i = r["_swing"].abs().idxmax()
    out["swing"] = round_ref(r.loc[i], {"player": winner_of(r.loc[i, "_swing"]), "margin": abs(r.loc[i, "_swing"])})
    i = r["_comb"].idxmin()
    out["toughest"] = round_ref(r.loc[i], {"m": r.loc[i, "Michael Round"], "s": r.loc[i, "Sarah Round"]})
    i = r["_comb"].idxmax()
    out["easiest"] = round_ref(r.loc[i], {"m": r.loc[i, "Michael Round"], "s": r.loc[i, "Sarah Round"]})
    return out


def _turf(r, min_rounds):
    """Each player's country with the biggest average round-score edge."""
    by = r.groupby("Country").agg(n=("Michael Round", "size"),
                                  diff=("_diff", "mean"))
    by = by[by["n"] >= min_rounds]
    out = {}
    if by.empty:
        return out
    m = by[by["diff"] > 0]
    s = by[by["diff"] < 0]
    if not m.empty:
        c = m["diff"].idxmax(); out["Michael"] = {"country": c, "edge": m.loc[c, "diff"], "n": int(m.loc[c, "n"])}
    if not s.empty:
        c = s["diff"].idxmin(); out["Sarah"] = {"country": c, "edge": -s.loc[c, "diff"], "n": int(s.loc[c, "n"])}
    return out


def _places(prounds, all_rounds, kind, iso2_of, lang_of):
    r = prounds.dropna(subset=["Country"])
    if r.empty:
        return None
    counts = r["Country"].value_counts()
    first_seen = all_rounds.dropna(subset=["Country"]).groupby("Country")["Date"].min()
    start = prounds["Date"].min()
    new = sorted(c for c in counts.index if first_seen.get(c, start) >= start)
    rr = r.dropna(subset=["Michael Round Score", "Sarah Round Score"])
    rr = rr.assign(_diff=rr["Michael Round"] - rr["Sarah Round"])
    turf = _turf(rr, 2 if kind == "month" else 3)
    if not turf:
        turf = _turf(rr, 1)
    langs = {}
    for _, row in r.iterrows():
        for lg in lang_of(row.get("Country"), row.get("Subdivision")):
            if lg and lg != "Other":
                langs[lg] = langs.get(lg, 0) + 1
    top_langs = sorted(langs.items(), key=lambda kv: -kv[1])[:3]
    return {"countries": [(c, int(n), iso2_of(c)) for c, n in counts.items()],
            "n_countries": len(counts), "n_rounds": len(r), "new": [(c, iso2_of(c)) for c in new],
            "turf": turf, "languages": top_langs}


def _eras(prounds):
    r = prounds.dropna(subset=["Year"])
    if r.empty:
        return None
    r = r.assign(Decade=(r["Year"] // 10 * 10).astype(int))
    rows = []
    for dec, g in r.groupby("Decade"):
        diff = (g["Michael Time"] - g["Sarah Time"]).mean()
        rows.append({"decade": int(dec), "n": len(g), "winner": winner_of(diff if pd.notna(diff) else 0)})
    oi, ni = r["Year"].idxmin(), r["Year"].idxmax()
    avg_off = {p: r[f"{p} Time Distance"].mean() for p in PLAYERS}
    return {"decades": rows, "oldest": round_ref(r.loc[oi]), "newest": round_ref(r.loc[ni]), "avg_off": avg_off,
            "top_decade": max(rows, key=lambda x: x["n"])}


def _world(pdays):
    w = pdays.dropna(subset=["Michael Percentile", "Sarah Percentile"], how="all")
    if w.empty:
        return None
    out = {"n_days": len(w)}
    for p in PLAYERS:
        pct = w[f"{p} Percentile"] * 100
        beat = w[w["Community Average"].notna()]
        out[p] = {"avg_pct": pct.mean(),
                  "beat": int((beat[f"{p} Total"] > beat["Community Average"]).sum()), "of": len(beat)}
        if pct.notna().any():
            i = pct.idxmax()
            out[p]["best"] = (pct[i], w.loc[i, "Date"])
    return out


def _superlatives(pdays, prounds):
    out = []
    det = prounds.dropna(subset=["Michael Round Score", "Sarah Round Score", "Country"])

    # Clutch / Comeback need full round-by-round scores for the day
    det_days = pdays[pdays["Detailed"]]
    clutch = {p: 0 for p in PLAYERS}
    comeback = {p: (0, None) for p in PLAYERS}
    for _, day in det_days.iterrows():
        rr = det[det["Date"] == day["Date"]].sort_values("Timeguessr Round")
        if len(rr) < 5:
            continue
        cum = (rr["Michael Round"] - rr["Sarah Round"]).cumsum().tolist()
        final = winner_of(day["Total Diff"])
        if final == "Tie":
            continue
        if winner_of(cum[3]) not in (final, "Tie"):
            clutch[final] += 1
        sign = 1 if final == "Michael" else -1
        deficit = max([-sign * c for c in cum[:4]] + [0])
        if deficit > comeback[final][0]:
            comeback[final] = (deficit, day["Date"])
    if any(clutch.values()):
        out.append({"icon": "🎯", "name": "Clutch", "blurb": "Days flipped in round 5",
                    "winner": compare(clutch["Michael"], clutch["Sarah"]),
                    "m": f'{clutch["Michael"]}', "s": f'{clutch["Sarah"]}'})
    if any(v[0] for v in comeback.values()):
        w = compare(comeback["Michael"][0], comeback["Sarah"][0])
        val, dt = comeback[w] if w != "Tie" else comeback["Michael"]
        out.append({"icon": "🔄", "name": "Comeback Kid", "blurb": "Biggest mid-game deficit overcome",
                    "winner": w, "detail": f"Down {val:,.0f}, still won", "date": dt})

    if len(pdays) >= 4:
        sd = {p: pdays[f"{p} Total"].std() for p in PLAYERS}
        out.append({"icon": "🧘", "name": "Steady Hand", "blurb": "Most consistent daily score",
                    "winner": compare(sd["Michael"], sd["Sarah"], higher_wins=False),
                    "m": f'±{sd["Michael"]:,.0f}', "s": f'±{sd["Sarah"]:,.0f}'})
        rng = {p: pdays[f"{p} Total"].max() - pdays[f"{p} Total"].min() for p in PLAYERS}
        out.append({"icon": "🎢", "name": "Boom or Bust", "blurb": "Widest gap between best and worst day",
                    "winner": compare(rng["Michael"], rng["Sarah"]),
                    "m": f'{rng["Michael"]:,.0f}', "s": f'{rng["Sarah"]:,.0f}'})

    perf = {p: int(prounds[f"{p} Geo Perfect"].sum() + prounds[f"{p} Time Perfect"].sum()) for p in PLAYERS}
    if any(perf.values()):
        out.append({"icon": "💯", "name": "Perfectionist", "blurb": "Perfect 5,000 geo or time scores",
                    "winner": compare(perf["Michael"], perf["Sarah"]),
                    "m": str(perf["Michael"]), "s": str(perf["Sarah"])})

    dist = {p: det.dropna(subset=[f"{p} Geography Distance"]) for p in PLAYERS}
    if all(not v.empty for v in dist.values()):
        best = {p: dist[p].loc[dist[p][f"{p} Geography Distance"].idxmin()] for p in PLAYERS}
        mv, sv = (best[p][f"{p} Geography Distance"] for p in PLAYERS)
        w = compare(mv, sv, higher_wins=False)
        row = best[w if w != "Tie" else "Michael"]
        out.append({"icon": "📍", "name": "Bullseye", "blurb": "Closest location guess",
                    "winner": w, "detail": f'{fmt_dist(min(mv, sv))} from {place_label(row)}', "date": row["Date"]})
        far = {p: int((dist[p][f"{p} Geography Distance"] > FAR_MISS_M).sum()) for p in PLAYERS}
        if any(far.values()):
            out.append({"icon": "🌊", "name": "Lost at Sea", "blurb": f"Guesses over {fmt_dist(FAR_MISS_M)} off",
                        "winner": compare(far["Michael"], far["Sarah"]),
                        "m": str(far["Michael"]), "s": str(far["Sarah"])})

    yrs = {p: det.dropna(subset=[f"{p} Time Distance"]) for p in PLAYERS}
    if all(not v.empty for v in yrs.values()):
        exact = {p: int((yrs[p][f"{p} Time Distance"] == 0).sum()) for p in PLAYERS}
        if any(exact.values()):
            out.append({"icon": "🏹", "name": "Sharpshooter", "blurb": "Exact-year guesses",
                        "winner": compare(exact["Michael"], exact["Sarah"]),
                        "m": str(exact["Michael"]), "s": str(exact["Sarah"])})
        worst = {p: yrs[p].loc[yrs[p][f"{p} Time Distance"].idxmax()] for p in PLAYERS}
        mv, sv = (worst[p][f"{p} Time Distance"] for p in PLAYERS)
        w = compare(mv, sv)
        row = worst[w if w != "Tie" else "Michael"]
        out.append({"icon": "⏳", "name": "Time Traveler", "blurb": "Biggest year miss",
                    "winner": w, "detail": f'{max(mv, sv):.0f} years off' + (f' ({int(row["Year"])})' if pd.notna(row["Year"]) else ""), "date": row["Date"]})
        both = det.dropna(subset=["Michael Time Guessed", "Sarah Time Guessed"])
        same = int((both["Michael Time Guessed"] == both["Sarah Time Guessed"]).sum())
        if same:
            out.append({"icon": "🧠", "name": "Same Brain", "blurb": "Rounds you both guessed the same year",
                        "winner": "Both", "detail": f"{same} round{'s' if same != 1 else ''}"})
    return out


# --------------------------------------------------------------------------
# Year-only sections
# --------------------------------------------------------------------------
def _year_numbers(pdays, prounds):
    det = prounds.dropna(subset=["Country"])
    out = {"days": len(pdays), "rounds": len(prounds), "countries": det["Country"].nunique()}
    for p in PLAYERS:
        out[p] = {"points": pdays[f"{p} Total"].sum(),
                  "perfect": int(prounds[f"{p} Geo Perfect"].sum() + prounds[f"{p} Time Perfect"].sum()),
                  "miles": prounds[f"{p} Geography Distance"].sum() / 1609.344 if prounds[f"{p} Geography Distance"].notna().any() else None,
                  "years_off": prounds[f"{p} Time Distance"].sum() if prounds[f"{p} Time Distance"].notna().any() else None}
    return out


def _calendar(pdays, year):
    w = dict(zip(pdays["Date"], pdays["Total Diff"].apply(winner_of)))
    dates = pd.date_range(f"{year}-01-01", f"{year}-12-31")
    return [(d, w.get(d)) for d in dates]


def _months(pdays):
    rows = []
    for per, g in pdays.groupby(pdays["Date"].dt.to_period("M")):
        v = _verdict(g)
        rows.append({"label": per.strftime("%b"), "winner": v["winner"], "margin": v["margin"],
                     "m_days": v["m_days"], "s_days": v["s_days"], "m_avg": v["m_avg"], "s_avg": v["s_avg"]})
    best = {}
    for p in PLAYERS:
        k = f"{p[0].lower()}_avg"
        b = max(rows, key=lambda r: r[k])
        best[p] = (b["label"], b[k])
    return {"rows": rows, "best": best}


def _records(days, start, end):
    """All-time bests (up to the end of the period) that were set inside it,
    plus how many times each player pushed their running best higher."""
    hist = days[days["Date"] <= end]
    recs = []
    for name, short in CATS:
        for p in PLAYERS:
            col = f"{p} {short}"
            if hist[col].isna().all():
                continue
            i = hist[col].idxmax()
            if start <= hist.loc[i, "Date"] <= end:
                recs.append({"player": p, "what": f"All-time best {name.lower()} day",
                             "value": hist.loc[i, col], "date": hist.loc[i, "Date"]})
    i = hist["Total Diff"].abs().idxmax()
    if start <= hist.loc[i, "Date"] <= end:
        recs.append({"player": winner_of(hist.loc[i, "Total Diff"]), "what": "Biggest win ever",
                     "value": abs(hist.loc[i, "Total Diff"]), "date": hist.loc[i, "Date"]})
    pbs = {}
    for p in PLAYERS:
        col = f"{p} Total"
        before = hist[hist["Date"] < start][col].max()
        run = before if pd.notna(before) else -np.inf
        n = 0
        for v in hist[(hist["Date"] >= start)][col]:
            if v > run:
                n += 1
                run = v
        pbs[p] = n
    return {"records": recs, "pbs": pbs}


def _top5(pdays, prounds, iso2_of):
    days = {p: pdays.nlargest(3, f"{p} Total")[[f"{p} Total", "Date"]].values.tolist() for p in PLAYERS}
    countries = prounds["Country"].dropna().value_counts().head(5)
    return {"days": days,
            "countries": [(c, int(n), iso2_of(c)) for c, n in countries.items()]}


def _improved(pdays, days, year):
    out = {}
    h1 = pdays[pdays["Date"].dt.month <= 6]
    h2 = pdays[pdays["Date"].dt.month > 6]
    prev = days[days["Date"].dt.year == year - 1]
    for p in PLAYERS:
        col = f"{p} Total"
        out[p] = {"h1": h1[col].mean() if len(h1) else None, "h2": h2[col].mean() if len(h2) else None,
                  "prev": prev[col].mean() if len(prev) else None, "now": pdays[col].mean()}
    gains = {p: (out[p]["h2"] - out[p]["h1"]) if out[p]["h1"] is not None and out[p]["h2"] is not None else None
             for p in PLAYERS}
    out["most_improved"] = compare(gains["Michael"], gains["Sarah"]) if None not in gains.values() else None
    out["gains"] = gains
    yoy = []
    if len(prev):
        for name, short in CATS:
            r = {"cat": name}
            for p in PLAYERS:
                r[p] = (prev[f"{p} {short}"].mean(), pdays[f"{p} {short}"].mean())
            yoy.append(r)
    out["yoy"] = yoy
    out["prev_year"] = year - 1
    return out


# --------------------------------------------------------------------------
# Entry point
# --------------------------------------------------------------------------
def fmt_dist(m):
    mi = m / 1609.344
    if mi < 0.1:
        return f"{m * 3.28084:,.0f} ft"
    return f"{mi:,.1f} mi" if mi < 10 else f"{mi:,.0f} mi"


def period_stats(rounds, days, kind, key, iso2_of, lang_of, today=None):
    start, end = period_bounds(kind, key)
    pdays = days[(days["Date"] >= start) & (days["Date"] <= end)].reset_index(drop=True)
    if pdays.empty:
        return None
    prounds = rounds[(rounds["Date"] >= start) & (rounds["Date"] <= end)]
    today = pd.Timestamp(today or pd.Timestamp.now()).normalize()
    label = key.strftime("%B %Y") if kind == "month" else str(key)

    S = {"kind": kind, "label": label, "in_progress": today <= end,
         "n_days": len(pdays), "n_rounds": len(prounds),
         "first": pdays["Date"].min(), "last": pdays["Date"].max(),
         "detailed_days": int(pdays["Detailed"].sum())}
    has_place = prounds.dropna(subset=["Country"])
    S["detail_since"] = (has_place["Date"].min() if not has_place.empty
                         and has_place["Date"].min() > S["first"] else None)
    S["verdict"] = _verdict(pdays)
    S["scores"] = _scores(pdays, days, kind, key)
    S["wins"] = _wins(pdays)
    S["race"] = _race(pdays) if len(pdays) >= 2 else None
    S["big_days"] = _big_days(pdays)
    S["moments"] = _moments(prounds)
    S["places"] = _places(prounds, rounds, kind, iso2_of, lang_of)
    S["eras"] = _eras(prounds)
    S["world"] = _world(pdays)
    S["superlatives"] = _superlatives(pdays, prounds)
    if kind == "year":
        S["numbers"] = _year_numbers(pdays, prounds)
        S["calendar"] = _calendar(pdays, key)
        S["months"] = _months(pdays)
        S["records"] = _records(days, start, end)
        S["top5"] = _top5(pdays, prounds, iso2_of)
        S["improved"] = _improved(pdays, days, key)
    return S
