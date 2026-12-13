"""Turns a wrapped_stats.period_stats() dict into a Wrapped-style slide deck:
one self-contained HTML document (rendered in a components iframe) with a
story progress bar, tap / arrow-key navigation, staggered reveals and
count-up numbers. Each slide builder returns "" when its data is missing,
and that slide is simply left out of the deck."""
import html
import pandas as pd

PLAYERS = ("Michael", "Sarah")


# --------------------------------------------------------------------------
# Tiny formatting helpers
# --------------------------------------------------------------------------
def esc(x):
    return html.escape(str(x))


def fnum(x, dec=0):
    return f"{x:,.{dec}f}"


def count(x, dec=0, prefix="", suffix=""):
    """A number that counts up when its slide appears."""
    return (f'<span class="count" data-to="{float(x):.4f}" data-dec="{dec}" data-pre="{esc(prefix)}" '
            f'data-suf="{esc(suffix)}">{esc(prefix)}{fnum(x, dec)}{esc(suffix)}</span>')


def dt(d, year=False):
    if d is None or pd.isna(d):
        return ""
    d = pd.Timestamp(d)
    s = f"{d.strftime('%b')} {d.day}"
    return f"{s}, {d.year}" if year else s


def chip(p, small=False):
    if p in ("Tie", "Both"):
        return f'<span class="chip pt{" sm" if small else ""}">{"Tie" if p == "Tie" else "Both of you"}</span>'
    return f'<span class="chip p{p[0].lower()}{" sm" if small else ""}">{p}</span>'


def flag(iso2, cls="flag"):
    if not iso2 or not isinstance(iso2, str) or len(iso2) != 2:
        return ""
    return f'<img class="{cls}" src="https://flagcdn.com/w80/{iso2.lower()}.png" alt="{iso2}">'


def ordinal(n):
    suf = "th" if 11 <= n % 100 <= 13 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suf}"


def rank_text(rank, unit):
    if not rank:
        return ""
    r, n = rank
    if r == 1:
        return f"Best {unit} of {n}"
    if r == n:
        return f"Lowest {unit} of {n}"
    return f"{ordinal(r)} best of {n} {unit}s"


def delta_text(d, vs):
    if d is None:
        return ""
    arrow, cls = ("▲", "up") if d > 0 else (("▼", "down") if d < 0 else ("•", ""))
    return f'<span class="delta {cls}">{arrow} {fnum(abs(d))} vs {esc(vs)}</span>'


def theme_for(winner):
    return {"Michael": "t-navy", "Sarah": "t-plum"}.get(winner, "t-ink")


def slide(theme, body, cls=""):
    return f'<section class="slide {theme} {cls}"><div class="inner">{body}</div></section>'


def kicker(text):
    return f'<div class="kicker r">{esc(text)}</div>'


# --------------------------------------------------------------------------
# Slides shared by months and years
# --------------------------------------------------------------------------
def s_intro(S):
    unit = "month" if S["kind"] == "month" else "year"
    badge = f'<div class="r badge">In progress · through {dt(S["last"])}</div>' if S["in_progress"] else ""
    title = S["label"] if S["kind"] == "month" else f'{S["label"]}'
    return slide("t-ink", f"""
        {kicker("TimeGuessr Wrapped" if S["kind"] == "month" else "The Year in Review")}
        <h1 class="r mega">{esc(title)}</h1>
        <div class="r lead">{count(S["n_days"])} days together · {count(S["n_rounds"])} rounds</div>
        {badge}
        <div class="r hint">Your {unit}, in {"a few" if unit == "month" else "a lot of"} slides. Tap or press → to start.</div>
    """, "intro")


def s_verdict(S):
    v = S["verdict"]
    unit = "month" if S["kind"] == "month" else "year"
    if v["winner"] == "Tie":
        head = f'<h1 class="r big">Dead heat.</h1>'
    else:
        head = f'<div class="r lead">This {unit} belongs to</div><h1 class="r mega">{esc(v["winner"])}</h1>'
    ties = f' <span class="muted">· {v["ties"]} tied</span>' if v["ties"] else ""
    return slide(theme_for(v["winner"]), f"""
        {kicker("The verdict")}
        {head}
        <div class="r scoreline">
          <div>{chip("Michael")}<div class="num xl">{count(v["m_days"])}</div><div class="muted">days won</div></div>
          <div class="dash">–</div>
          <div>{chip("Sarah")}<div class="num xl">{count(v["s_days"])}</div><div class="muted">days won</div></div>
        </div>
        <div class="r lead">Won by {count(v["margin"])} points overall{ties}</div>
        <div class="r muted">Average day: Michael {fnum(v["m_avg"])} · Sarah {fnum(v["s_avg"])}</div>
    """)


def s_scores(S):
    sc = S["scores"]
    unit = "month" if S["kind"] == "month" else "year"
    show_rank = sc["n_periods"] >= 3
    rows = ""
    for r in sc["rows"]:
        top = 50000 if r["cat"] == "Total" else 25000
        if pd.isna(r["m_avg"]) or pd.isna(r["s_avg"]):
            continue
        players = ""
        for p in PLAYERS:
            k = p[0].lower()
            pct = max(2, min(100, r[f"{k}_avg"] / top * 100))
            rk = rank_text(r[f"{k}_rank"], unit) if show_rank else ""
            players += f"""
              <div class="sc-row">
                <div class="sc-name">{chip(p, True)}</div>
                <div class="sc-bar"><div class="fill {k}" style="width:{pct:.1f}%"></div></div>
                <div class="sc-val">{count(r[f"{k}_avg"])}</div>
                <div class="sc-note">{esc(rk)} {delta_text(r[f"{k}_delta"], sc["prev_label"])}</div>
              </div>"""
        rows += f'<div class="r sc-block"><div class="sc-cat">{esc(r["cat"])} <span class="muted">avg / day</span></div>{players}</div>'
    return slide("t-sand", f"""{kicker("Score report")}<h2 class="r">How the {unit} scored</h2>{rows}""")


def s_wins(S):
    cards = ""
    for w in S["wins"]:
        tot = max(1, w["m"] + w["s"] + w["t"])
        cards += f"""
        <div class="r card">
          <div class="card-title">{esc(w["cat"])}</div>
          <div class="num lg"><span class="mc">{w["m"]}</span><span class="muted"> – </span><span class="scol">{w["s"]}</span></div>
          <div class="splitbar"><div class="m" style="width:{w["m"]/tot*100:.1f}%"></div><div class="t" style="width:{w["t"]/tot*100:.1f}%"></div><div class="s" style="width:{w["s"]/tot*100:.1f}%"></div></div>
          <div class="muted small">Longest streak: <span class="mc">M {w["m_streak"]}</span> · <span class="scol">S {w["s_streak"]}</span>{f" · {w['t']} tied" if w["t"] else ""}</div>
        </div>"""
    lc = S["race"]["lead_changes"] if S["race"] else 0
    leader = S["verdict"]["winner"]
    if lc == 0 and leader != "Tie":
        lead_line = f"{leader} led the points race wire to wire."
    else:
        lead_line = f"The points lead changed hands {lc} time{'s' if lc != 1 else ''}."
    return slide("t-navy", f"""
        {kicker("Head to head")}
        <h2 class="r">Days won, by category</h2>
        <div class="grid3">{cards}</div>
        <div class="r lead">{lead_line}</div>
    """)


def race_svg(race, kind):
    cum = [0.0] + [float(x) for x in race["cum"]]
    dates = [None] + list(race["dates"])
    W, H, pl, pr, pt, pb = 820, 260, 10, 70, 14, 26
    n = len(cum)
    m = max(1.0, max(abs(x) for x in cum))
    xs = [pl + i / (n - 1) * (W - pl - pr) for i in range(n)]
    mid = pt + (H - pt - pb) / 2
    half = (H - pt - pb) / 2
    ys = [mid - c / m * half for c in cum]
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y in zip(xs, ys))
    area = f"{xs[0]:.1f},{mid:.1f} {line} {xs[-1]:.1f},{mid:.1f}"
    # x labels: months for a year, a few dates for a month
    labels = ""
    if kind == "year":
        seen, last_x = set(), -100
        for x, d in zip(xs[1:], dates[1:]):
            if d.month not in seen:
                seen.add(d.month)
                if x - last_x >= 34:
                    labels += f'<text x="{x:.1f}" y="{H-6}" class="ax">{d.strftime("%b")}</text>'
                    last_x = x
    else:
        step = max(1, (n - 1) // 6)
        for i in range(1, n, step):
            labels += f'<text x="{xs[i]:.1f}" y="{H-6}" class="ax">{dt(dates[i])}</text>'
    final = cum[-1]
    fc = "var(--mbar)" if final > 0 else ("var(--sbar)" if final < 0 else "#aaa")
    return f"""
    <svg viewBox="0 0 {W} {H}" class="race" preserveAspectRatio="none">
      <defs>
        <clipPath id="above"><rect x="0" y="0" width="{W}" height="{mid:.1f}"/></clipPath>
        <clipPath id="below"><rect x="0" y="{mid:.1f}" width="{W}" height="{H}"/></clipPath>
      </defs>
      <text x="{pl}" y="{pt+10}" class="ax lbl">Michael ahead ↑</text>
      <text x="{pl}" y="{H-pb-4}" class="ax lbl">Sarah ahead ↓</text>
      <polygon points="{area}" clip-path="url(#above)" fill="var(--mbar)" opacity=".35"/>
      <polygon points="{area}" clip-path="url(#below)" fill="var(--sbar)" opacity=".35"/>
      <line x1="{pl}" x2="{W-pr}" y1="{mid:.1f}" y2="{mid:.1f}" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="4 4"/>
      <polyline points="{line}" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linejoin="round" class="draw"/>
      <circle cx="{xs[-1]:.1f}" cy="{ys[-1]:.1f}" r="5" fill="{fc}" stroke="currentColor" stroke-width="2"/>
      <text x="{xs[-1]+10:.1f}" y="{ys[-1]+5:.1f}" class="ax end">{'+' if final >= 0 else '−'}{fnum(abs(final))}</text>
      {labels}
    </svg>"""


def s_race(S):
    r = S["race"]
    if not r:
        return ""
    sw = r["swing"]
    lead = winner_of_final(r["final"])
    return slide("t-ink", f"""
        {kicker("The race")}
        <h2 class="r">Running points margin</h2>
        <div class="r">{race_svg(r, S["kind"])}</div>
        <div class="r lead">Biggest single-day swing: {chip(sw["winner"], True)} by {fnum(sw["margin"])} on {dt(sw["date"])}</div>
        <div class="r muted">{f"{lead} finished {fnum(abs(r['final']))} points clear." if lead != "Tie" else "All square at the finish."}</div>
    """)


def winner_of_final(x):
    return "Michael" if x > 0 else ("Sarah" if x < 0 else "Tie")


def s_big_days(S):
    b = S["big_days"]
    year = S["kind"] == "year"
    cols = ""
    for p in PLAYERS:
        k = p[0].lower()
        if year and S.get("top5"):
            tops = "".join(f'<div class="li"><span class="num md">{fnum(sc)}</span> <span class="muted">{dt(d)}</span></div>'
                           for sc, d in S["top5"]["days"][p])
            best = f'<div class="muted small">Top 3 days</div>{tops}'
        else:
            sc, d = b[p]["best"]
            best = f'<div class="muted small">Best day</div><div class="num lg">{count(sc)}</div><div class="muted">{dt(d)}</div>'
        wsc, wd = b[p]["worst"]
        cols += f"""
        <div class="r card">
          <div>{chip(p)}</div>
          {best}
          <div class="muted small" style="margin-top:10px">Worst day</div>
          <div class="num md">{fnum(wsc)}</div><div class="muted">{dt(wd)}</div>
        </div>"""
    lg = b["largest"]
    tight = b.get("tightest")
    tight_html = (f'<div class="r lead">Tightest win: {chip(tight["winner"], True)} by just {fnum(tight["margin"])} on {dt(tight["date"])}</div>'
                  if tight else "")
    return slide("t-plum", f"""
        {kicker("Big days")}
        <h2 class="r">Highs and lows</h2>
        <div class="grid2">{cols}</div>
        <div class="r lead">Largest win: {chip(lg["winner"], True)} by {fnum(lg["margin"])} on {dt(lg["date"])}</div>
        {tight_html}
    """)


def _place(ref, iso2_of):
    f = flag(iso2_of(ref.get("country")), "flag sm")
    yr = f' · {ref["year"]}' if ref.get("year") else ""
    return f'{f} {esc(ref["place"])}<span class="muted">{yr} · {dt(ref["date"])} R{ref["round"]}</span>'


def s_moments(S, iso2_of):
    m = S["moments"]
    if not m:
        return ""
    br, sw, tg, ez = m["best_round"], m["swing"], m["toughest"], m["easiest"]
    cards = f"""
      <div class="r card"><div class="card-title">🌟 Best round</div>
        <div>{chip(br["player"], True)} <span class="num md">{fnum(br["score"])}</span></div>
        <div class="small">{_place(br, iso2_of)}</div></div>
      <div class="r card"><div class="card-title">⚡ Biggest swing</div>
        <div>{chip(sw["player"], True)} won the round by <span class="num md">{fnum(sw["margin"])}</span></div>
        <div class="small">{_place(sw, iso2_of)}</div></div>
      <div class="r card"><div class="card-title">🧊 Toughest round</div>
        <div><span class="mc">M {fnum(tg["m"])}</span> · <span class="scol">S {fnum(tg["s"])}</span></div>
        <div class="small">{_place(tg, iso2_of)}</div></div>
      <div class="r card"><div class="card-title">🍰 Easiest round</div>
        <div><span class="mc">M {fnum(ez["m"])}</span> · <span class="scol">S {fnum(ez["s"])}</span></div>
        <div class="small">{_place(ez, iso2_of)}</div></div>"""
    return slide("t-red", f"""{kicker("Moments")}<h2 class="r">Rounds to remember</h2><div class="grid2">{cards}</div>{since_note(S)}""")


def since_note(S):
    return (f'<div class="r muted small">Round details are recorded from {dt(S["detail_since"], True)} onward.</div>'
            if S.get("detail_since") else "")


def s_places(S):
    pl = S["places"]
    if not pl:
        return ""
    cap = 40
    flags = "".join(
        f'<div class="fl" title="{esc(c)}: {n}">{flag(i) or esc(c[:3])}<span>{n}</span></div>'
        for c, n, i in pl["countries"][:cap])
    more = f'<div class="fl more">+{len(pl["countries"]) - cap}</div>' if len(pl["countries"]) > cap else ""
    top_c, top_n, top_i = pl["countries"][0]
    new = ""
    if pl["new"]:
        new_flags = " ".join(f'{flag(i, "flag sm")} {esc(c)}' for c, i in pl["new"][:6])
        extra = f' +{len(pl["new"]) - 6} more' if len(pl["new"]) > 6 else ""
        new = f'<div class="r line"><b>New on the map:</b> {new_flags}{extra}</div>'
    turf = ""
    for p in PLAYERS:
        t = pl["turf"].get(p)
        if t:
            turf += (f'<div class="r line">{chip(p, True)}\'s turf: <b>{esc(t["country"])}</b> '
                     f'<span class="muted">(+{fnum(t["edge"])} / round over {t["n"]} rounds)</span></div>')
    langs = ""
    if pl["languages"]:
        langs = '<div class="r line"><b>Signs you read most:</b> ' + ", ".join(
            f'{esc(lg)} <span class="muted">({n})</span>' for lg, n in pl["languages"]) + "</div>"
    return slide("t-sand", f"""
        {kicker("Places")}
        <h2 class="r">You visited {count(pl["n_countries"])} countries</h2>
        <div class="r flags">{flags}{more}</div>
        <div class="r line"><b>Most visited:</b> {flag(top_i, "flag sm")} {esc(top_c)} <span class="muted">({top_n} rounds)</span></div>
        {new}{turf}{langs}{since_note(S)}
    """)


def s_eras(S):
    e = S["eras"]
    if not e:
        return ""
    mx = max(d["n"] for d in e["decades"])
    bars = ""
    for d in e["decades"]:
        cls = {"Michael": "m", "Sarah": "s"}.get(d["winner"], "t")
        bars += (f'<div class="col"><div class="cnt">{d["n"]}</div><div class="bar {cls}" style="height:{max(4, d["n"] / mx * 100):.0f}%"></div>'
                 f'<div class="lbl">{d["decade"]}s</div></div>')
    o, nw, td = e["oldest"], e["newest"], e["top_decade"]
    off = e["avg_off"]
    return slide("t-navy", f"""
        {kicker("Eras")}
        <h2 class="r">Your {td["decade"]}s era</h2>
        <div class="r muted">Bars show photos per decade, coloured by who scored better on time.</div>
        <div class="r decades">{bars}</div>
        <div class="r line">Oldest photo: <b>{o["year"]}</b> · {esc(o["place"])} &nbsp;·&nbsp; Newest: <b>{nw["year"]}</b> · {esc(nw["place"])}</div>
        <div class="r line">Average miss: {chip("Michael", True)} {fnum(off["Michael"], 1)} yrs · {chip("Sarah", True)} {fnum(off["Sarah"], 1)} yrs</div>
        {since_note(S)}
    """)


def s_world(S):
    w = S["world"]
    if not w:
        return ""
    cols = ""
    for p in PLAYERS:
        x = w[p]
        best = f'<div class="muted small">Best day: top {100 - x["best"][0]:.1f}% · {dt(x["best"][1])}</div>' if x.get("best") else ""
        cols += f"""
        <div class="r card center">
          <div>{chip(p)}</div>
          <div class="num xl">{count(x["avg_pct"], 1, suffix="%")}</div>
          <div class="muted">average percentile</div>
          <div class="line">Beat the community on <b>{x["beat"]}</b> of {x["of"]} days</div>
          {best}
        </div>"""
    return slide("t-ink", f"""
        {kicker("Vs. the world")}
        <h2 class="r">How you stacked up against everyone else</h2>
        <div class="grid2">{cols}</div>
        <div class="r muted small">Based on {w["n_days"]} day{"s" if w["n_days"] != 1 else ""} with community data.</div>
    """)


def s_superlatives(S):
    sups = S["superlatives"]
    if not sups:
        return ""
    cards = ""
    for x in sups:
        if "m" in x:
            stat = f'<div class="small"><span class="mc">M {esc(x["m"])}</span> · <span class="scol">S {esc(x["s"])}</span></div>'
        else:
            when = f' · {dt(x["date"])}' if x.get("date") is not None else ""
            stat = f'<div class="small">{esc(x["detail"])}<span class="muted">{when}</span></div>'
        cards += f"""
        <div class="r sup">
          <div class="sup-icon">{x["icon"]}</div>
          <div class="sup-name">{esc(x["name"])}</div>
          <div class="muted small">{esc(x["blurb"])}</div>
          <div class="sup-win">{chip(x["winner"], True)}</div>
          {stat}
        </div>"""
    return slide("t-ink", f"""{kicker("Superlatives")}<h2 class="r">And the award goes to…</h2><div class="sups">{cards}</div>""")


def s_outro(S):
    v = S["verdict"]
    tally = {p: sum(1 for x in S["superlatives"] if x["winner"] == p) for p in PLAYERS}
    lines = [f'<div class="line">Record: <span class="mc">Michael {v["m_days"]}</span> – <span class="scol">Sarah {v["s_days"]}</span>'
             + (f' <span class="muted">({v["ties"]} tied)</span>' if v["ties"] else "") + "</div>",
             f'<div class="line">Average day: Michael {fnum(v["m_avg"])} · Sarah {fnum(v["s_avg"])}</div>']
    if S["superlatives"]:
        lines.append(f'<div class="line">Superlatives won: Michael {tally["Michael"]} · Sarah {tally["Sarah"]}</div>')
    if S.get("places"):
        lines.append(f'<div class="line">{S["places"]["n_countries"]} countries · {S["n_rounds"]} rounds</div>')
    if S.get("moments"):
        br = S["moments"]["best_round"]
        lines.append(f'<div class="line">Best round: {br["player"]} · {fnum(br["score"])} in {esc(br["place"])}</div>')
    unit = "month" if S["kind"] == "month" else "year"
    champ = "All square" if v["winner"] == "Tie" else f'{esc(v["winner"])} takes the {unit}'
    return slide(theme_for(v["winner"]), f"""
        {kicker("That's a wrap")}
        <div class="r summary">
          <div class="sum-label">{esc(S["label"])}{" · in progress" if S["in_progress"] else ""}</div>
          <div class="sum-champ">{champ}</div>
          {"".join(lines)}
        </div>
        <button class="r replay" onclick="go(0)">↺ Watch again</button>
    """)


# --------------------------------------------------------------------------
# Year-only slides
# --------------------------------------------------------------------------
def s_numbers(S):
    n = S["numbers"]
    tiles = (f'<div class="r tile"><div class="num xl">{count(n["days"])}</div><div class="muted">days played together</div></div>'
             f'<div class="r tile"><div class="num xl">{count(n["rounds"])}</div><div class="muted">rounds</div></div>'
             f'<div class="r tile"><div class="num xl">{count(n["countries"])}</div><div class="muted">countries seen</div></div>')
    rows = ""
    for label, key, dec, suf in (("Points scored", "points", 0, ""), ("Perfect scores", "perfect", 0, ""),
                                 ("Miles off, all told", "miles", 0, " mi"), ("Years off, all told", "years_off", 0, " yrs")):
        vals = [n[p][key] for p in PLAYERS]
        if any(v is None for v in vals):
            continue
        rows += (f'<div class="r nrow"><div class="nlbl">{label}</div>'
                 f'<div class="nval"><span class="chip pm sm">M</span> {count(vals[0], dec, suffix=suf)}</div>'
                 f'<div class="nval"><span class="chip ps sm">S</span> {count(vals[1], dec, suffix=suf)}</div></div>')
    return slide("t-red", f"""{kicker("The year in numbers")}<div class="grid3">{tiles}</div><div class="nrows">{rows}</div>{since_note(S)}""")


def s_months(S):
    m = S["months"]
    tiles = ""
    for r in m["rows"]:
        cls = {"Michael": "m", "Sarah": "s"}.get(r["winner"], "t")
        tiles += (f'<div class="r mtile {cls}"><div class="mt-l">{r["label"]}</div>'
                  f'<div class="mt-r">{r["m_days"]}–{r["s_days"]}</div><div class="mt-m">+{fnum(r["margin"])}</div></div>')
    won = {p: sum(1 for r in m["rows"] if r["winner"] == p) for p in PLAYERS}
    best = " · ".join(f'{chip(p, True)} {m["best"][p][0]} ({fnum(m["best"][p][1])} avg)' for p in PLAYERS)
    return slide("t-sand", f"""
        {kicker("Month by month")}
        <h2 class="r">Michael took {won["Michael"]} month{"s" if won["Michael"] != 1 else ""}, Sarah took {won["Sarah"]}</h2>
        <div class="mtiles">{tiles}</div>
        <div class="r line">Best month: {best}</div>
    """)


def s_calendar(S):
    cal = S["calendar"]
    first = cal[0][0]
    offset = first.weekday()  # Monday = 0
    cells = ['<div class="cd x"></div>'] * offset
    for d, w in cal:
        cls = {"Michael": "m", "Sarah": "s", "Tie": "t"}.get(w, "n")
        cells.append(f'<div class="cd {cls}" title="{dt(d)}{": " + w if w else ""}"></div>')
    months = ""
    for i in range(1, 13):
        m1 = pd.Timestamp(year=first.year, month=i, day=1)
        col = (offset + (m1 - first).days) // 7
        months += f'<span style="left:{col * 16}px">{m1.strftime("%b")}</span>'
    counts = {k: sum(1 for _, w in cal if w == k) for k in ("Michael", "Sarah", "Tie")}
    return slide("t-ink", f"""
        {kicker("Every day of the year")}
        <h2 class="r">{S["label"]}, one square at a time</h2>
        <div class="r calwrap"><div class="calmonths">{months}</div><div class="cal">{"".join(cells)}</div></div>
        <div class="r legend"><span class="cd m"></span> Michael {counts["Michael"]} <span class="cd s"></span> Sarah {counts["Sarah"]}
          <span class="cd t"></span> Tie {counts["Tie"]} <span class="cd n"></span> Not played together</div>
    """)


def s_records(S):
    rec = S["records"]
    if not rec["records"] and not any(rec["pbs"].values()):
        return ""
    lines = "".join(
        f'<div class="r line">{chip(r["player"], True)} <b>{esc(r["what"])}</b>: {fnum(r["value"])} <span class="muted">· {dt(r["date"])}</span></div>'
        for r in rec["records"])
    if not lines:
        lines = '<div class="r line muted">No all-time records fell this year.</div>'
    pbs = " · ".join(f'{chip(p, True)} {rec["pbs"][p]} time{"s" if rec["pbs"][p] != 1 else ""}' for p in PLAYERS)
    return slide("t-plum", f"""
        {kicker("Records")}
        <h2 class="r">All-time records set in {esc(S["label"])}</h2>
        {lines}
        <div class="r lead" style="margin-top:18px">New personal-best total: {pbs}</div>
    """)


def s_improved(S):
    im = S["improved"]
    cols = ""
    for p in PLAYERS:
        x = im[p]
        h = ""
        if x["h1"] is not None and x["h2"] is not None:
            g = x["h2"] - x["h1"]
            h = f'<div class="line">Jan–Jun {fnum(x["h1"])} → Jul–Dec {fnum(x["h2"])} {delta_text(g, "first half")}</div>'
        y = ""
        if x["prev"] is not None:
            y = f'<div class="line">{im["prev_year"]}: {fnum(x["prev"])} → {S["label"]}: {fnum(x["now"])} {delta_text(x["now"] - x["prev"], str(im["prev_year"]))}</div>'
        cols += f'<div class="r card">{chip(p)}<div class="muted small">Average day</div>{h}{y}</div>'
    head = (f'<h2 class="r">Most improved: {chip(im["most_improved"])}</h2>'
            if im["most_improved"] not in (None, "Tie") else '<h2 class="r">Growth check</h2>')
    yoy = ""
    if im["yoy"]:
        rows = "".join(
            f'<tr><td>{esc(r["cat"])}</td>'
            + "".join(f'<td>{fnum(r[p][0])} → <b>{fnum(r[p][1])}</b></td>' for p in PLAYERS) + "</tr>"
            for r in im["yoy"])
        yoy = (f'<table class="r yoy"><tr><th>avg / day</th><th class="mc">Michael</th><th class="scol">Sarah</th></tr>{rows}</table>')
    return slide("t-red", f"""{kicker("Growth")}{head}<div class="grid2">{cols}</div>{yoy}""")


# --------------------------------------------------------------------------
# Deck assembly
# --------------------------------------------------------------------------
def build_deck(S, iso2_of, height=600):
    if S["kind"] == "month":
        slides = [s_intro(S), s_verdict(S), s_scores(S), s_wins(S), s_race(S), s_big_days(S),
                  s_moments(S, iso2_of), s_places(S), s_eras(S), s_world(S), s_superlatives(S), s_outro(S)]
    else:
        slides = [s_intro(S), s_numbers(S), s_verdict(S), s_months(S), s_calendar(S), s_scores(S), s_wins(S),
                  s_race(S), s_big_days(S), s_records(S), s_moments(S, iso2_of), s_places(S), s_eras(S),
                  s_world(S), s_improved(S), s_superlatives(S), s_outro(S)]
    slides = [s for s in slides if s]
    segs = "".join('<div class="seg"><div></div></div>' for _ in slides)
    return (f'<!DOCTYPE html><html><head><meta charset="utf-8"><style>{CSS.replace("__H__", str(height))}</style></head><body>'
            f'<div class="deck" id="deck"><div class="progress">{segs}</div>{"".join(slides)}'
            f'<button class="nav prev" aria-label="Previous">‹</button><button class="nav next" aria-label="Next">›</button>'
            f'<div class="counter"></div></div><script>{JS}</script></body></html>')


CSS = r"""
@import url('https://fonts.googleapis.com/css2?family=Poppins:wght@400;500;600;700;800;900&display=swap');
* { box-sizing: border-box; }
html, body { margin: 0; padding: 0; background: transparent; font-family: 'Poppins', sans-serif; }
.deck { position: relative; height: __H__px; max-width: 980px; margin: 0 auto; border-radius: 22px; overflow: hidden;
        box-shadow: 0 12px 40px rgba(0,0,0,.25); user-select: none; cursor: pointer; outline: none; }
.progress { position: absolute; top: 12px; left: 16px; right: 16px; display: flex; gap: 5px; z-index: 5; }
.seg { flex: 1; height: 4px; border-radius: 3px; background: rgba(127,127,127,.35); overflow: hidden; }
.seg > div { height: 100%; width: 0; background: currentColor; transition: width .35s ease; }
.seg.done > div, .seg.on > div { width: 100%; }
.counter { position: absolute; bottom: 12px; right: 20px; font-size: 12px; opacity: .6; z-index: 5; }
.nav { position: absolute; top: 50%; transform: translateY(-50%); z-index: 6; width: 40px; height: 40px; border-radius: 50%;
       border: none; background: rgba(127,127,127,.25); color: inherit; font-size: 26px; line-height: 36px; cursor: pointer; }
.nav:hover { background: rgba(127,127,127,.45); }
.nav.prev { left: 12px; } .nav.next { right: 12px; }

.slide { position: absolute; inset: 0; display: none; padding: 40px 70px 34px; overflow: hidden; }
.slide.active { display: flex; }
.slide .inner { margin: auto 0; width: 100%; }
.intro .inner, .slide.center .inner { text-align: center; }

/* Themes: --fg text, --mbar/--sbar player colours readable on that background */
.t-ink   { background: radial-gradient(circle at 85% 10%, #5a2c28 0, transparent 45%), linear-gradient(140deg, #2b2a27, #3a3935); color: #eae8dc; --mbar: #8f96ff; --sbar: #ff7fc8; --acc: #db5049; }
.t-navy  { background: radial-gradient(circle at 15% 90%, #3b37c9 0, transparent 50%), linear-gradient(140deg, #221e8f, #0f0c4a); color: #fff; --mbar: #a9aeff; --sbar: #ff8fd0; --acc: #ffd36b; }
.t-plum  { background: radial-gradient(circle at 85% 85%, #c4157f 0, transparent 50%), linear-gradient(140deg, #8a005c, #3f002a); color: #fff; --mbar: #a9aeff; --sbar: #ffb3df; --acc: #ffd36b; }
.t-red   { background: radial-gradient(circle at 10% 10%, #f07a6f 0, transparent 45%), linear-gradient(140deg, #db5049, #8f2722); color: #fff; --mbar: #d4d6ff; --sbar: #ffd3ee; --acc: #ffe08a; }
.t-sand  { background: radial-gradient(circle at 90% 0%, #f6f4ea 0, transparent 50%), linear-gradient(140deg, #eae8dc, #d4d1c3); color: #3a3935; --mbar: #221e8f; --sbar: #8a005c; --acc: #db5049; }
.deck { color: #eae8dc; }

.kicker { font-size: 13px; font-weight: 700; letter-spacing: 3px; text-transform: uppercase; color: var(--acc); margin-bottom: 8px; }
h1, h2 { margin: 0 0 14px; line-height: 1.05; font-weight: 900; letter-spacing: -1px; }
.mega { font-size: 82px; text-transform: uppercase; }
.big { font-size: 64px; }
h2 { font-size: 34px; }
.lead { font-size: 20px; font-weight: 600; margin: 10px 0; }
.muted { opacity: .7; }
.small { font-size: 13px; }
.hint { margin-top: 40px; font-size: 14px; opacity: .65; }
.badge { display: inline-block; margin-top: 12px; padding: 4px 14px; border-radius: 20px; background: var(--acc); color: #fff; font-size: 13px; font-weight: 700; }
.line { font-size: 16px; margin: 8px 0; }
.num { font-weight: 900; letter-spacing: -1px; line-height: 1.05; }
.num.xl { font-size: 58px; } .num.lg { font-size: 40px; } .num.md { font-size: 24px; }
.mc { color: var(--mbar); font-weight: 700; } .scol { color: var(--sbar); font-weight: 700; }

.chip { display: inline-block; padding: 2px 12px; border-radius: 20px; font-weight: 700; color: #fff; font-size: 15px;
        border: 1.5px solid rgba(255,255,255,.55); vertical-align: middle; }
.chip.sm { font-size: 12px; padding: 1px 9px; }
.chip.pm { background: #221e8f; } .chip.ps { background: #8a005c; } .chip.pt { background: #77756e; }

.scoreline { display: flex; align-items: center; justify-content: flex-start; gap: 40px; margin: 18px 0; text-align: center; }
.scoreline .dash { font-size: 50px; font-weight: 900; opacity: .5; }

.card { background: rgba(255,255,255,.10); border-radius: 16px; padding: 16px 18px; }
.t-sand .card { background: rgba(255,255,255,.55); }
.card.center { text-align: center; }
.card-title { font-weight: 800; font-size: 15px; margin-bottom: 6px; }
.grid2 { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin: 12px 0; }
.grid3 { display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px; margin: 12px 0; }
.li { margin: 2px 0; }

.splitbar { display: flex; height: 10px; border-radius: 6px; overflow: hidden; margin: 10px 0 8px; background: rgba(127,127,127,.3); }
.splitbar .m { background: var(--mbar); } .splitbar .s { background: var(--sbar); } .splitbar .t { background: #999; }

.sc-block { margin: 10px 0 16px; }
.sc-cat { font-weight: 800; font-size: 17px; margin-bottom: 4px; }
.sc-row { display: grid; grid-template-columns: 90px 1fr 90px 290px; gap: 12px; align-items: center; margin: 4px 0; }
.sc-bar { height: 12px; border-radius: 6px; background: rgba(0,0,0,.1); overflow: hidden; }
.sc-bar .fill { height: 100%; border-radius: 6px; transform-origin: left; }
.slide.active .sc-bar .fill { animation: grow 1s ease both; }
.sc-bar .fill.m { background: var(--mbar); } .sc-bar .fill.s { background: var(--sbar); }
.sc-val { font-weight: 800; font-size: 18px; text-align: right; }
.sc-note { font-size: 12px; opacity: .85; }
.delta { font-weight: 700; margin-left: 6px; white-space: nowrap; }
.delta.up { color: #2e9e5b; } .delta.down { color: #d0453f; }
.t-ink .delta.up, .t-navy .delta.up, .t-plum .delta.up, .t-red .delta.up { color: #8ff0b4; }
.t-ink .delta.down, .t-navy .delta.down, .t-plum .delta.down, .t-red .delta.down { color: #ffb0a8; }

.race { width: 100%; height: 270px; overflow: visible; }
.race .ax { fill: currentColor; opacity: .6; font-size: 12px; font-family: Poppins, sans-serif; }
.race .ax.lbl { opacity: .45; }
.race .ax.end { opacity: 1; font-weight: 800; font-size: 15px; }
.slide.active .race .draw { stroke-dasharray: 4000; stroke-dashoffset: 4000; animation: draw 1.6s ease forwards .3s; }

.flags { display: flex; flex-wrap: wrap; gap: 8px; margin: 10px 0 14px; }
.fl { position: relative; }
.fl img { width: 44px; height: 30px; object-fit: cover; border-radius: 4px; box-shadow: 0 1px 3px rgba(0,0,0,.3); display: block; }
.fl span { position: absolute; right: -6px; bottom: -6px; background: #3a3935; color: #fff; font-size: 10px; font-weight: 700;
           border-radius: 8px; padding: 0 5px; }
.fl.more { font-weight: 800; align-self: center; padding: 0 6px; }
.flag.sm { width: 22px; height: 15px; object-fit: cover; border-radius: 2px; vertical-align: middle; }

.decades { display: flex; align-items: flex-end; gap: 8px; height: 190px; margin: 14px 0; }
.decades .col { flex: 1; height: 100%; display: flex; flex-direction: column; justify-content: flex-end; align-items: center; }
.decades .bar { width: 100%; border-radius: 6px 6px 0 0; transform-origin: bottom; }
.slide.active .decades .bar { animation: growv .9s ease both; }
.decades .bar.m { background: var(--mbar); } .decades .bar.s { background: var(--sbar); } .decades .bar.t { background: #999; }
.decades .cnt { font-size: 11px; font-weight: 700; opacity: .8; }
.decades .lbl { font-size: 10px; opacity: .75; margin-top: 4px; white-space: nowrap; }

.sups { display: grid; grid-template-columns: repeat(5, 1fr); gap: 10px; margin-top: 8px; }
.sup { background: rgba(255,255,255,.08); border-radius: 14px; padding: 10px 12px; font-size: 13px; }
.sup .small { font-size: 12px; }
.sup-icon { font-size: 22px; line-height: 1; }
.sup-name { font-weight: 800; font-size: 15px; margin-top: 4px; }
.sup-win { margin: 6px 0 4px; }

.summary { background: rgba(255,255,255,.12); border-radius: 20px; padding: 26px 30px; max-width: 620px; }
.sum-label { font-size: 13px; letter-spacing: 3px; text-transform: uppercase; opacity: .75; }
.sum-champ { font-size: 40px; font-weight: 900; letter-spacing: -1px; margin: 4px 0 12px; }
.replay { margin-top: 18px; padding: 8px 22px; border-radius: 22px; border: 2px solid currentColor; background: transparent;
          color: inherit; font: 700 14px Poppins, sans-serif; cursor: pointer; }

.tile { background: rgba(255,255,255,.12); border-radius: 16px; padding: 14px 18px; }
.nrows { margin-top: 12px; }
.nrow { display: grid; grid-template-columns: 220px 1fr 1fr; gap: 12px; align-items: center; padding: 8px 0;
        border-bottom: 1px solid rgba(255,255,255,.15); }
.nlbl { font-weight: 600; } .nval { font-size: 24px; font-weight: 900; }

.mtiles { display: grid; grid-template-columns: repeat(6, 1fr); gap: 10px; margin: 14px 0; }
.mtile { border-radius: 12px; padding: 10px 12px; color: #fff; }
.mtile.m { background: #221e8f; } .mtile.s { background: #8a005c; } .mtile.t { background: #77756e; }
.mt-l { font-weight: 900; font-size: 20px; } .mt-r { font-weight: 700; } .mt-m { font-size: 12px; opacity: .8; }

.calwrap { margin: 14px 0; }
.calmonths { position: relative; height: 16px; font-size: 11px; opacity: .7; margin-bottom: 4px; }
.calmonths span { position: absolute; top: 0; }
.cal { display: grid; grid-auto-flow: column; grid-template-rows: repeat(7, 13px); grid-auto-columns: 13px; gap: 3px; }
.cd { width: 13px; height: 13px; border-radius: 3px; display: inline-block; vertical-align: middle; }
.cd.m { background: var(--mbar); } .cd.s { background: var(--sbar); } .cd.t { background: #aaa; }
.cd.n { background: rgba(255,255,255,.08); } .cd.x { background: transparent; }
.legend { font-size: 13px; display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
.legend .cd { margin-left: 10px; }

.yoy { border-collapse: collapse; margin-top: 10px; font-size: 15px; }
.yoy th, .yoy td { padding: 5px 18px 5px 0; text-align: left; }

/* reveal animation: each .r gets --i set by JS for a stagger */
.slide.active .r { animation: rise .55s cubic-bezier(.2,.7,.2,1) both; animation-delay: calc(var(--i, 0) * 90ms); }
@keyframes rise { from { opacity: 0; transform: translateY(22px); } to { opacity: 1; transform: none; } }
@keyframes grow { from { transform: scaleX(0); } to { transform: scaleX(1); } }
@keyframes growv { from { transform: scaleY(0); } to { transform: scaleY(1); } }
@keyframes draw { to { stroke-dashoffset: 0; } }
"""

JS = r"""
const deck = document.getElementById('deck');
const slides = [...deck.querySelectorAll('.slide')];
const segs = [...deck.querySelectorAll('.seg')];
const counter = deck.querySelector('.counter');
let cur = 0;
slides.forEach(s => s.querySelectorAll('.r').forEach((el, i) => el.style.setProperty('--i', i)));

function fmt(v, dec) { return v.toLocaleString('en-US', {minimumFractionDigits: dec, maximumFractionDigits: dec}); }
function runCounts(s) {
  s.querySelectorAll('.count').forEach(el => {
    const to = parseFloat(el.dataset.to), dec = +el.dataset.dec, pre = el.dataset.pre, suf = el.dataset.suf;
    const t0 = performance.now(), dur = 1100;
    function step(t) {
      const k = Math.min(1, (t - t0) / dur), e = 1 - Math.pow(1 - k, 3);
      el.textContent = pre + fmt(to * e, dec) + suf;
      if (k < 1) requestAnimationFrame(step);
    }
    requestAnimationFrame(step);
  });
}
function go(i) {
  cur = Math.max(0, Math.min(slides.length - 1, i));
  slides.forEach((s, k) => s.classList.toggle('active', k === cur));
  segs.forEach((g, k) => { g.classList.toggle('done', k < cur); g.classList.toggle('on', k === cur); });
  deck.style.color = getComputedStyle(slides[cur]).color;
  counter.textContent = (cur + 1) + ' / ' + slides.length;
  runCounts(slides[cur]);
}
deck.addEventListener('click', e => {
  if (e.target.closest('button')) return;
  const r = deck.getBoundingClientRect();
  (e.clientX - r.left) < r.width * 0.3 ? go(cur - 1) : go(cur + 1);
});
deck.querySelector('.prev').addEventListener('click', () => go(cur - 1));
deck.querySelector('.next').addEventListener('click', () => go(cur + 1));
document.addEventListener('keydown', e => {
  if (e.key === 'ArrowRight' || e.key === ' ') { e.preventDefault(); go(cur + 1); }
  if (e.key === 'ArrowLeft') { e.preventDefault(); go(cur - 1); }
});
go(0);
"""
