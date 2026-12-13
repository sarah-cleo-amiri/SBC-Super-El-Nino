#!/usr/bin/env python3
"""
Santa Barbara Channel marine-heatwave data builder.

Builds data/channel.json (plus two CSV exports) for the dashboard in index.html.

Data
  Primary: NOAA NDBC standard meteorological buoy data, served by NOAA NMFS SWFSC ERD's
           CoastWatch ERDDAP (dataset cwwcNDBCMet). Daily means and daily sample counts
           are computed server-side with orderByMean / orderByCount, so one request covers
           every buoy and every year.
  Backup:  NDBC's own text files (historical/stdmet, stdmet/<Mon>, realtime2). Used for a
           buoy only when ERDDAP fails, and to top up the last few days if ERDDAP lags.

Method (Hobday et al. 2016, Progress in Oceanography; Hobday et al. 2018, Oceanography)
  * Daily mean sea surface temperature (NDBC WTMP) per buoy, UTC days; the current,
    incomplete UTC day is left out of the daily series.
  * Climatology per day of year from a baseline period (default 1991-2020, clipped to each
    buoy's record): mean and 90th percentile over an 11-day window, then a 31-day
    moving average.
  * Marine heatwave: SST above the 90th percentile for at least 5 days; events separated by
    2 days or less are joined; gaps of up to 3 missing days are interpolated for detection.
  * Category from the peak anomaly as a multiple of (threshold - climatology):
    1 Moderate, 2 Strong, 3 Severe, 4 Extreme.
  * Monthly anomaly = mean of daily anomalies in the month (needs 10 or more good days).

Usage
  python pipeline/build_data.py                    # fetch live data, write data/
  python pipeline/build_data.py --cache raw.csv.gz # also save the daily table
  python pipeline/build_data.py --offline raw.csv.gz  # rebuild from a saved table
"""
from __future__ import annotations

import argparse
import datetime as dt
import gzip
import io
import json
import math
import sys
import time
import urllib.parse
from pathlib import Path

import numpy as np
import pandas as pd
import requests

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
ERDDAP = "https://coastwatch.pfeg.noaa.gov/erddap"
DATASET = "cwwcNDBCMet"
NDBC = "https://www.ndbc.noaa.gov/data"
HEADERS = {"User-Agent": "sb-channel-heat/1.0 (marine heatwave dashboard; python-requests)"}
MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
CATEGORY = ["none", "Moderate", "Strong", "Severe", "Extreme"]


def log(*a):
    print(*a, file=sys.stderr, flush=True)


# --------------------------------------------------------------------------- HTTP
def http_get(url, *, timeout=300, tries=5, allow_404=False):
    """GET with retries on timeouts and 5xx/429 (ERDDAP answers 503 when busy)."""
    last = None
    for k in range(tries):
        try:
            r = requests.get(url, timeout=timeout, headers=HEADERS)
        except requests.RequestException as e:
            last = e
        else:
            if r.status_code == 404 and allow_404:
                return None
            if r.status_code < 400:
                return r
            if r.status_code not in (408, 429, 500, 502, 503, 504):
                raise RuntimeError(f"HTTP {r.status_code} for {url}\n{r.text[:400]}")
            last = f"HTTP {r.status_code}"
        if k < tries - 1:
            wait = 10 * 2 ** k
            log(f"    retry in {wait}s ({last})")
            time.sleep(wait)
    raise RuntimeError(f"giving up on {url}: {last}")


# ------------------------------------------------------------------------- ERDDAP
def erddap_var(name="WTMP"):
    """Find the dataset's real variable name. ERDDAP renamed wtmp -> WTMP in Nov 2026;
    matching case-insensitively keeps this working if it changes again."""
    r = http_get(f"{ERDDAP}/info/{DATASET}/index.csv", timeout=120)
    info = pd.read_csv(io.StringIO(r.text))
    names = info.loc[info["Row Type"] == "variable", "Variable Name"].astype(str).tolist()
    for v in names:
        if v.lower() == name.lower():
            return v
    raise RuntimeError(f"{name} not in {DATASET}; variables: {names}")


def erddap_table(query):
    url = f"{ERDDAP}/tabledap/{DATASET}.csv?" + urllib.parse.quote(query, safe="&=,~")
    r = http_get(url, timeout=900)
    # Row 2 of an ERDDAP .csv holds units.
    return pd.read_csv(io.StringIO(r.text), skiprows=[1], dtype={"station": str})


def fetch_erddap_daily(ids, var):
    sel = f'station=~"({"|".join(ids)})"'
    base = f"station,time,{var}&{sel}&{var}!=NaN"
    mean = erddap_table(base + '&orderByMean("station,time/1day")')
    time.sleep(2)
    count = erddap_table(base + '&orderByCount("station,time/1day")')
    out = []
    for d, col in ((mean, "sst"), (count, "n")):
        d = d.rename(columns={var: col})
        d["date"] = pd.to_datetime(d["time"].str[:10])
        out.append(d[["station", "date", col]])
    df = out[0].merge(out[1], on=["station", "date"], how="left")
    df["source"] = "erddap"
    return df


def fetch_erddap_latest(ids, var):
    """Most recent non-missing reading per buoy within the last 10 days."""
    sel = f'station=~"({"|".join(ids)})"'
    q = f'station,time,{var}&{sel}&{var}!=NaN&time>=now-10days&orderByMax("station,time")'
    d = erddap_table(q).rename(columns={var: "sst"})
    d["time"] = pd.to_datetime(d["time"], utc=True)
    return {r.station: (r.time, float(r.sst)) for r in d.itertuples()}


# --------------------------------------------------------------- NDBC text files
def parse_ndbc_text(text):
    """Parse any vintage of NDBC stdmet text: 2- or 4-digit years, with or without a
    minute column, '#'-commented or bare headers, MM / 99.0 / 999.0 missing codes."""
    lines = [l for l in text.splitlines() if l.strip()]
    if not lines:
        return pd.DataFrame(columns=["time", "sst"])
    header = lines[0].lstrip("#").split()
    rows = [l.split() for l in lines[1:] if not l.lstrip().startswith("#")]
    # Some years list a trailing TIDE column their rows leave out: pad short rows.
    n = len(header)
    rows = [(r + ["MM"] * n)[:n] for r in rows if len(r) >= min(n, header.index("WTMP") + 1 if "WTMP" in header else n)]
    if not rows or "WTMP" not in header:
        return pd.DataFrame(columns=["time", "sst"])
    df = pd.DataFrame(rows, columns=header)
    num = lambda c: pd.to_numeric(df[c], errors="coerce")
    year = num(header[0])
    year = year.where(year >= 100, year + 1900)
    minute = num("mm") if "mm" in df else pd.Series(0, index=df.index)
    t = pd.to_datetime(dict(year=year, month=num("MM"), day=num("DD"), hour=num("hh"),
                            minute=minute), errors="coerce", utc=True)
    w = num("WTMP")
    w = w.where(w < 90)
    return pd.DataFrame({"time": t, "sst": w}).dropna()


def daily_from_raw(raw):
    raw = raw.drop_duplicates("time").sort_values("time")
    if raw.empty:
        return pd.DataFrame(columns=["date", "sst", "n"])
    day = raw["time"].dt.tz_convert(None).dt.floor("D")
    g = raw.groupby(day)["sst"]
    return pd.DataFrame({"date": g.mean().index, "sst": g.mean().values, "n": g.count().values})


def fetch_ndbc(sid, first_year, today, realtime_only=False):
    frames = []
    get = lambda u: http_get(u, allow_404=True, tries=3, timeout=120)
    gz = lambda r: parse_ndbc_text(gzip.decompress(r.content).decode("latin-1"))

    def month_file(y, m):
        # Monthly files are named <id><code><year>.txt.gz with code 1-9, a, b, c for Jan-Dec;
        # the newest month may still be a plain <id>.txt.
        r = get(f"{NDBC}/stdmet/{MON[m - 1]}/{sid}{'123456789abc'[m - 1]}{y}.txt.gz")
        if r is not None:
            return gz(r)
        if y == today.year:
            r = get(f"{NDBC}/stdmet/{MON[m - 1]}/{sid}.txt")
            if r is not None:
                return parse_ndbc_text(r.text)
        return None

    if not realtime_only:
        for y in range(first_year, today.year):
            r = get(f"{NDBC}/historical/stdmet/{sid}h{y}.txt.gz")
            if r is not None:
                frames.append(gz(r))
            elif y == today.year - 1:  # early in a year the annual file may not be posted yet
                frames += [f for f in (month_file(y, m) for m in range(1, 13)) if f is not None]
        frames += [f for f in (month_file(today.year, m) for m in range(1, today.month + 1)) if f is not None]
    r = get(f"{NDBC}/realtime2/{sid}.txt")
    if r is not None:
        frames.append(parse_ndbc_text(r.text))
    raw = pd.concat(frames) if frames else pd.DataFrame(columns=["time", "sst"])
    d = daily_from_raw(raw)
    d["station"] = sid
    d["source"] = "ndbc"
    latest = None
    if not raw.empty:
        last = raw.sort_values("time").iloc[-1]
        latest = (last["time"], float(last["sst"]))
    return d, latest


# ----------------------------------------------------------------------- method
def doy366(index):
    """Day of year on a 366-day calendar: Feb 29 = 60, Mar 1 = 61 in every year."""
    d = index.dayofyear.values.copy()
    d[(~index.is_leap_year) & (index.month > 2)] += 1
    return d


def _circ_fill(a):
    ok = ~np.isnan(a)
    if ok.all() or not ok.any():
        return a
    x = np.arange(a.size)
    return np.interp(x, x[ok], a[ok], period=a.size)


def _circ_smooth(a, width):
    h = width // 2
    ext = np.concatenate([a[-h:], a, a[:h]])
    return np.convolve(ext, np.ones(width) / width, mode="valid")


def climatology(s, years, window=5, smooth=31, pctile=90):
    idx = s.index
    keep = np.isin(idx.year, years) & ~np.isnan(s.values)
    vals, d = s.values[keep], doy366(idx[keep])
    mean, thr = np.full(366, np.nan), np.full(366, np.nan)
    for k in range(1, 367):
        dist = np.abs(d - k)
        dist = np.minimum(dist, 366 - dist)
        sel = vals[dist <= window]
        if sel.size >= 10:
            mean[k - 1] = sel.mean()
            thr[k - 1] = np.percentile(sel, pctile)
    mean = _circ_smooth(_circ_fill(mean), smooth)
    thr = _circ_smooth(_circ_fill(thr), smooth)
    return mean, thr


def choose_baseline(s, cfg):
    y0, y1 = cfg["baseline"]
    counts = s.groupby(s.index.year).count()
    good = counts[counts >= 182].index.astype(int)
    years = [y for y in good if y0 <= y <= y1]
    if len(years) >= cfg["min_baseline_years"]:
        return years, False
    years = [y for y in good if y < s.index[-1].year]  # whole record, last year excluded
    return years, True


def runs(mask):
    """(start, end) index pairs of consecutive True values."""
    m = np.concatenate([[False], mask, [False]]).astype(int)
    edges = np.flatnonzero(np.diff(m))
    return list(zip(edges[::2], edges[1::2] - 1))


def detect(s, mean, thr, min_dur=5, max_gap=2, max_pad=3):
    d = doy366(s.index)
    clim, p90 = mean[d - 1], thr[d - 1]
    filled = s.interpolate(limit=max_pad, limit_area="inside").values
    with np.errstate(invalid="ignore"):
        exceed = filled > p90
    spans = [r for r in runs(exceed) if r[1] - r[0] + 1 >= min_dur]
    merged = []
    for a, b in spans:
        if merged and a - merged[-1][1] - 1 <= max_gap:
            merged[-1] = (merged[-1][0], b)
        else:
            merged.append((a, b))
    cat = np.where(np.isnan(s.values), -1, 0)
    events = []
    last_valid = int(np.flatnonzero(~np.isnan(s.values))[-1])
    for a, b in merged:
        x = filled[a:b + 1]
        anom = x - clim[a:b + 1]
        ratio = anom / (p90[a:b + 1] - clim[a:b + 1])
        daily = np.clip(np.floor(np.nan_to_num(ratio, nan=1.0)), 1, 4).astype(int)
        cat[a:b + 1] = daily
        p = int(np.nanargmax(anom))
        events.append({
            "start": s.index[a].strftime("%Y-%m-%d"),
            "end": s.index[b].strftime("%Y-%m-%d"),
            "days": int(b - a + 1),
            "peak": s.index[a + p].strftime("%Y-%m-%d"),
            "imax": round(float(anom[p]), 2),
            "imean": round(float(np.nanmean(anom)), 2),
            "icum": round(float(np.nansum(anom)), 1),
            "peak_sst": round(float(x[p]), 2),
            "cat": int(np.clip(math.floor(ratio[p]), 1, 4)),
            "ongoing": bool(b >= last_valid),
        })
    return events, cat, s.values - clim


def r(x, nd=2):
    return None if x is None or (isinstance(x, float) and math.isnan(x)) else round(float(x), nd)


def rl(a, nd=2):
    return [r(v, nd) for v in a]


# --------------------------------------------------------------------- per buoy
def build_station(meta, daily, latest_obs, cfg, today):
    s = (daily.drop_duplicates("date", keep="last").set_index("date")["sst"]
         .astype(float).sort_index())
    s = s[s.index < pd.Timestamp(today)]                    # leave out today's partial day
    s = s.where(s.between(4, 32))
    s = s.asfreq("D")
    med = s.rolling(15, center=True, min_periods=5).median()
    spikes = (s - med).abs() > 6
    if spikes.any():
        log(f"    QC removed {int(spikes.sum())} spike day(s)")
    s[spikes] = np.nan
    s = s.loc[s.first_valid_index():s.last_valid_index()]

    years, fallback = choose_baseline(s, cfg)
    mean, thr = climatology(s, years)
    events, cat, anom = detect(s, mean, thr)

    frame = pd.DataFrame({"sst": s.values, "anom": anom, "cat": cat}, index=s.index)
    valid = frame["sst"].notna()
    m = frame.resample("MS")
    n_ok = valid.resample("MS").sum()
    msst = m["sst"].mean().where(n_ok >= 10)
    manom = m["anom"].mean().where(n_ok >= 10)
    mhw_days = (frame["cat"] > 0).resample("MS").sum()
    mcat = frame["cat"].where(frame["cat"] >= 0).resample("MS").max()
    mcat = mcat.where(n_ok >= 1)

    # Record-warm days for their date of the year, last 60 days
    d366 = doy366(s.index)
    recs = []
    for i in range(max(0, len(s) - 60), len(s)):
        v = s.values[i]
        if np.isnan(v):
            continue
        prior = s.values[(d366 == d366[i]) & (s.index.year < s.index[i].year)]
        prior = prior[~np.isnan(prior)]
        if prior.size >= 5 and v > prior.max():
            recs.append(s.index[i].strftime("%Y-%m-%d"))
    imax = int(np.nanargmax(s.values))

    # Latest reading and current state
    last_day = s.last_valid_index()
    latest = None
    if latest_obs:
        t, v = latest_obs
        t = pd.Timestamp(t).tz_convert("UTC")
        k = doy366(pd.DatetimeIndex([t.tz_localize(None).normalize()]))[0] - 1
        clim_t, thr_t = mean[k], thr[k]
        ratio = (v - clim_t) / (thr_t - clim_t)
        latest = {"time": t.strftime("%Y-%m-%dT%H:%MZ"), "sst": r(v, 1), "anom": r(v - clim_t),
                  "clim": r(clim_t), "thr": r(thr_t),
                  "ratio": r(ratio), "above": bool(v > thr_t)}
    age = (pd.Timestamp(today) - last_day).days if last_day is not None else 9999
    # live: reported in the last 2 days; quiet: silent up to 60 days; retired: longer
    status = "live" if age <= 2 else ("quiet" if age <= 60 else "retired")
    ongoing = events[-1] if events and events[-1]["ongoing"] else None
    last7 = frame["anom"].iloc[-7:]

    rec_start = len(s) - 400
    a10 = np.where(np.isnan(anom), np.nan, np.round(anom * 10))
    return {
        **{k: meta[k] for k in ("id", "name", "short", "where", "group", "operator", "hull", "lat", "lon")},
        "note": meta.get("note"),
        "label": meta.get("label"),
        "first": s.index[0].strftime("%Y-%m-%d"),
        "last_day": last_day.strftime("%Y-%m-%d"),
        "status": status,
        "days_since": int(age),
        "baseline": {"years": [int(min(years)), int(max(years))], "n": len(years),
                     "fallback": fallback, "short": len(years) < 15},
        "clim": {"mean": rl(mean), "p90": rl(thr)},
        "monthly": {"start": msst.index[0].strftime("%Y-%m"), "sst": rl(msst.values),
                    "anom": rl(manom.values), "mhw": [int(x) for x in mhw_days.values],
                    "cat": [None if math.isnan(x) else int(x) for x in mcat.values]},
        "daily": {"start": s.index[0].strftime("%Y-%m-%d"),
                  "anom10": [None if math.isnan(x) else int(x) for x in a10],
                  "cat": "".join("." if c < 0 else str(c) for c in cat)},
        "recent": {"start": s.index[max(0, rec_start)].strftime("%Y-%m-%d"),
                   "sst": rl(s.values[max(0, rec_start):], 2)},
        "events": events,
        "records": {"dates": recs, "max": {"date": s.index[imax].strftime("%Y-%m-%d"),
                                           "sst": r(s.values[imax])}},
        "latest": latest,
        "now": {"event": ongoing, "anom7": r(last7.mean()),
                "cat": int(cat[-1]) if len(cat) else -1},
    }


def composite(stations, group):
    """Channel-wide view: mean of each buoy's own anomaly; heatwave = any buoy in one."""
    sel = [s for s in stations if s["group"] == group]
    m_frames, d_frames, c_frames = [], [], []
    for s in sel:
        mi = pd.period_range(s["monthly"]["start"], periods=len(s["monthly"]["anom"]), freq="M")
        m_frames.append(pd.Series(s["monthly"]["anom"], index=mi, dtype=float, name=s["id"]))
        di = pd.date_range(s["daily"]["start"], periods=len(s["daily"]["anom10"]), freq="D")
        d_frames.append(pd.Series(s["daily"]["anom10"], index=di, dtype=float, name=s["id"]))
        c_frames.append(pd.Series([int(c) if c != "." else -1 for c in s["daily"]["cat"]],
                                  index=di, name=s["id"]))
    M = pd.concat(m_frames, axis=1)
    D = pd.concat(d_frames, axis=1)
    C = pd.concat(c_frames, axis=1).fillna(-1)
    cmax = C.max(axis=1).astype(int)
    mhw_days = (cmax > 0).groupby(cmax.index.to_period("M")).sum().reindex(M.index).fillna(0)
    mcat = cmax.where(cmax >= 0).groupby(cmax.index.to_period("M")).max().reindex(M.index)
    dmean = D.mean(axis=1)
    return {
        "ids": [s["id"] for s in sel],
        "monthly": {"start": str(M.index[0]), "anom": rl(M.mean(axis=1).values),
                    "n": [int(x) for x in M.notna().sum(axis=1).values],
                    "mhw": [int(x) for x in mhw_days.values],
                    "cat": [None if math.isnan(x) else int(x) for x in mcat.values]},
        "daily": {"start": D.index[0].strftime("%Y-%m-%d"),
                  "anom10": [None if math.isnan(x) else int(round(x)) for x in dmean.values],
                  "cat": "".join("." if c < 0 else str(c) for c in cmax.values)},
    }


# ------------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default=HERE / "stations.json")
    ap.add_argument("--out", default=ROOT / "data")
    ap.add_argument("--cache", help="save the merged daily table here (.csv.gz)")
    ap.add_argument("--offline", help="rebuild from a saved daily table, no network")
    ap.add_argument("--source", choices=["auto", "ndbc"], default="auto",
                    help="auto: ERDDAP first, NDBC files as backup; ndbc: skip ERDDAP")
    args = ap.parse_args()

    cfg = json.loads(Path(args.config).read_text())
    metas = cfg["stations"]
    ids = [m["id"] for m in metas]
    now = dt.datetime.now(dt.timezone.utc)
    today = now.date()
    latest, notes = {}, []

    if args.offline:
        daily = pd.read_csv(args.offline, dtype={"station": str}, parse_dates=["date"])
        today = daily["date"].max().date()  # the cache's last day is the partial one
        source = "offline"
    else:
        try:
            if args.source == "ndbc":
                raise RuntimeError("--source ndbc requested")
            var = erddap_var("WTMP")
            log(f"ERDDAP {DATASET}: daily means of {var} for {len(ids)} buoys")
            daily = fetch_erddap_daily(ids, var)
            try:
                latest = fetch_erddap_latest(ids, var)
            except Exception as e:  # not fatal
                log(f"  latest-reading query failed: {e}")
            source = "erddap"
        except Exception as e:
            log(f"ERDDAP failed ({e}); falling back to NDBC text files for every buoy")
            notes.append("ERDDAP unavailable; built from NDBC text files")
            daily, source = pd.DataFrame(columns=["station", "date", "sst", "n", "source"]), "ndbc"

        parts = [daily]
        for m in metas:
            sid = m["id"]
            have = daily[daily["station"] == sid]
            lag = (pd.Timestamp(today) - have["date"].max()).days if len(have) else None
            if lag is None:
                log(f"  {sid}: not in ERDDAP result, reading NDBC files")
                first = int(m.get("first_year", 1980))  # missing years just 404
                d, lt = fetch_ndbc(sid, first, today)
            elif 2 < lag <= 60:
                log(f"  {sid}: ERDDAP is {lag} days behind, topping up from NDBC realtime2")
                d, lt = fetch_ndbc(sid, today.year, today, realtime_only=True)
                d = d[d["date"] > have["date"].max()]
            else:
                continue
            if len(d):
                parts.append(d)
            if lt and (sid not in latest or lt[0] > latest[sid][0]):
                latest[sid] = lt
        daily = pd.concat(parts, ignore_index=True)
        if args.cache:
            daily.to_csv(args.cache, index=False)

    n_min = cfg.get("min_obs_per_day", 6)
    daily = daily[daily["n"].isna() | (daily["n"] >= n_min)]

    stations = []
    for m in metas:
        d = daily[daily["station"] == m["id"]]
        log(f"  {m['id']} {m['name']}: {len(d)} days")
        if d["sst"].notna().sum() < 365:
            notes.append(f"{m['id']} skipped: under a year of data")
            continue
        stations.append(build_station(m, d, latest.get(m["id"]), cfg, today))

    if sum(s["status"] == "live" for s in stations) == 0:
        log("No buoy has recent data; leaving the existing data files untouched.")
        sys.exit(1)

    out = {
        "generated": now.strftime("%Y-%m-%dT%H:%MZ"),
        "through": max(s["last_day"] for s in stations),
        "source": source,
        "notes": notes,
        "config": {"baseline": cfg["baseline"], "min_obs_per_day": n_min,
                   "method": "Hobday et al. 2016/2018: 11-day window, 31-day smoothing, "
                             "90th percentile, 5-day minimum, 2-day gaps joined"},
        "stations": stations,
        "channel": composite(stations, cfg.get("channel_group", "channel")),
    }
    outdir = Path(args.out)
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = outdir / "channel.json.tmp"
    tmp.write_text(json.dumps(out, separators=(",", ":"), allow_nan=False))
    tmp.replace(outdir / "channel.json")

    # Friendly exports for anyone who wants the numbers
    rows = []
    for s in stations:
        mo = s["monthly"]
        idx = pd.period_range(mo["start"], periods=len(mo["anom"]), freq="M")
        for p, sst, an, mh, ct in zip(idx, mo["sst"], mo["anom"], mo["mhw"], mo["cat"]):
            rows.append([s["id"], s["name"], str(p), sst, an, mh, ct])
    pd.DataFrame(rows, columns=["station", "name", "month", "sst_c", "anomaly_c",
                                "heatwave_days", "max_category"]).to_csv(
        outdir / "monthly_anomalies.csv", index=False)
    ev = [{"station": s["id"], "name": s["name"], **e} for s in stations for e in s["events"]]
    pd.DataFrame(ev).to_csv(outdir / "heatwave_events.csv", index=False)
    log(f"wrote {outdir/'channel.json'} ({(outdir/'channel.json').stat().st_size/1024:.0f} KB), "
        f"{len(stations)} buoys, data through {out['through']}")


if __name__ == "__main__":
    main()
