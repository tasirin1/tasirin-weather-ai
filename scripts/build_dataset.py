#!/usr/bin/env python3
"""Build dataset v1 for tasirin-weather-ai from free-text weather logs.

Sources are read-only. Unparseable values stay empty; nothing is invented.
Usage:
  python3 scripts/build_dataset.py [--hourly PATH] [--calibration PATH] [--out DIR]
Env overrides: WEATHER_HOURLY, WEATHER_CALIBRATION, WEATHER_OUT
"""
import argparse, csv, os, re, sys
from datetime import datetime, timedelta
from pathlib import Path

HOME = Path.home()
DEF_HOURLY = HOME / "workspace/goals/survei-kondisi-cuaca-di-tempat-sayang/hidden_files/data-per-jam.md"
DEF_CAL = HOME / "workspace/goals/survei-kondisi-cuaca-di-tempat-sayang/hidden_files/kalibrasi-cuaca.md"

SOURCES = [
    ("weather_com", r"weather\.com"), ("bmkg", r"BMKG"), ("meteoblue", r"meteoblue"),
    ("weather_and_climate", r"weather-and-climate"), ("open_meteo", r"Open-Meteo"),
    ("windy", r"Windy"), ("ventusky", r"Ventusky"), ("openweather", r"OpenWeather"),
    ("tomorrow_io", r"Tomorrow\.io"), ("weatherapi", r"WeatherAPI"),
    ("yr_no", r"Yr\.no"), ("wttr", r"wttr\.in"), ("accuweather", r"AccuWeather"),
    ("ecmwf_ifs", r"ECMWF-IFS langsung"), ("aifs", r"AIFS langsung"),
]
SEGMENTS = [s[1] for s in SOURCES] + [r"TETANGGA", r"MODEL", r"RADAR", r"SATELIT",
    r"PETIR", r"NASA", r"BMKG-WARN", r"PASANG", r"TMA", r"ATMOS", r"SIM", r"VONIS"]

def num(s):
    if s is None: return ""
    try: return float(s.replace(",", "."))
    except ValueError: return ""

def first(pat, text, flags=0):
    m = re.search(pat, text, flags)
    return m.group(1) if m else None

def segment(line, label):
    """Text after 'label:' up to the next known segment label."""
    m = re.search(r"(?:^|\|)\s*" + label + r"\s*:", line)
    if not m: return ""
    rest = line[m.end():]
    stops = [re.search(r"\|\s*(?:" + s + r")\s*[:\s(]", rest) for s in SEGMENTS]
    stops = [s.start() for s in stops if s]
    return rest[:min(stops)] if stops else rest

def pop_of(seg, hour):
    """PoP for the run hour if an 'HH:00 ... NN%' entry exists, else first NN%."""
    if not seg or re.match(r"\s*NA\b", seg): return ""
    m = re.search(rf"\b{hour:02d}:00\b[^|]{{0,80}}?(?:PoP\s*)?(\d{{1,3}})\s*%", seg)
    if m: return num(m.group(1))
    return num(first(r"(?:PoP\s*)(\d{1,3})\s*%", seg) or first(r"(\d{1,3})\s*%", seg))

def mm_of(seg, hour):
    if not seg or re.match(r"\s*NA\b", seg): return ""
    m = re.search(rf"\b{hour:02d}:00\b[^|]{{0,60}}?(\d+(?:[.,]\d+)?)\s*mm", seg)
    if m: return num(m.group(1))
    return num(first(r"(\d+(?:[.,]\d+)?)\s*mm", seg))

def parse_hourly(path):
    rows = []
    for line in Path(path).read_text(errors="replace").splitlines():
        m = re.match(r"(\d{4}-\d{2}-\d{2}) (\d{2}):(\d{2}) WIB\s*\|", line)
        if not m: continue
        ts = datetime.strptime(f"{m.group(1)} {m.group(2)}:{m.group(3)}", "%Y-%m-%d %H:%M")
        hour = ts.hour
        r = {"timestamp": ts.strftime("%Y-%m-%d %H:%M"), "hour": hour,
             "stale": 1 if re.search(r"\b(BASI|STALE)\b", line) else 0}
        for name, label in SOURCES:
            seg = segment(line, label)
            r[f"pop_{name}"] = pop_of(seg, hour)
            r[f"mm_{name}"] = mm_of(seg, hour)
        sim = segment(line, r"SIM")
        r["sim_pct"] = pop_of(sim, hour) if sim else ""
        r["sim_stale"] = 1 if re.search(r"\b(BASI|STALE)\b", sim) else (0 if sim else "")
        vonis = segment(line, r"VONIS")
        vm = re.search(rf"\b{hour:02d}:00\b[^|]{{0,60}}?~?\s*(\d{{1,3}})(?:\s*[–-]\s*\d{{1,3}})?\s*%", vonis)
        r["vonis_pct"] = num(vm.group(1)) if vm else num(first(r"~?\s*(\d{1,3})(?:\s*[–-]\s*\d{1,3})?\s*%", vonis))
        radar = segment(line, r"RADAR")
        r["radar_echo"] = 0 if re.search(r"bersih|tanpa gema|tak ada gema|tidak ada gema", radar, re.I) else \
                          (1 if re.search(r"gema", radar, re.I) else "")
        atmos = segment(line, r"ATMOS")
        r["aqi"] = num(first(r"AQI[^0-9]{0,12}(\d{2,3})", atmos))
        r["pm25"] = num(first(r"PM2\.5\s*(\d+(?:[.,]\d+)?)", atmos))
        r["pm10"] = num(first(r"PM10\s*(\d+(?:[.,]\d+)?)", atmos))
        r["pressure_hpa"] = num(first(r"tekanan\s*(\d{4}(?:[.,]\d+)?)", atmos))
        r["humidity_pct"] = num(first(r"lembap\s*(\d{1,3})", atmos))
        r["wind_kmh"] = num(first(r"angin\s*(\d+(?:[.,]\d+)?)", atmos))
        r["gust_kmh"] = num(first(r"gust\s*(\d+(?:[.,]\d+)?)", atmos))
        r["feels_c"] = num(first(r"terasa[^0-9]{0,16}(\d{2}(?:[.,]\d+)?)", atmos))
        r["uv"] = num(first(r"UV\s*(\d+(?:[.,]\d+)?)", atmos))
        om = segment(line, r"Open-Meteo")
        r["cape"] = num(first(r"CAPE\s*(\d+)", om))
        rows.append(r)
    rows.sort(key=lambda x: x["timestamp"])
    return rows

CONDITIONS = ["Hujan lebat + petir", "Hujan + petir", "Hujan, tanpa petir",
              "Berawan sebagian", "Angin kencang", "Gerimis", "Mendung", "Cerah", "Hujan"]
HEAT_WIND = ["Panas banget", "Biasa aja", "Gerah", "Sejuk", "Sepoi-sepoi", "Tenang", "Kencang"]

def label_of(cond, text):
    rain = lightning = ""
    if cond:
        if cond.startswith(("Hujan", "Gerimis")): rain = 1
        elif cond in ("Mendung", "Cerah", "Berawan sebagian"): rain = 0
        if "+ petir" in cond: lightning = 1
        elif "tanpa petir" in cond: lightning = 0
    if rain == "" and re.search(r"\bHUJAN (KECIL|LAGI|DERAS|LEBAT)\b|hujan (kecil|deras|lebat) (mulai|turun)", text):
        rain = 1
    if lightning == "" and re.search(r"ADA PETIRNYA|petirnya \*\*sudah beberapa kali", text):
        lightning = 1
    return rain, lightning

def find_condition(text):
    for c in CONDITIONS + HEAT_WIND:
        if re.search(r'["“*]' + re.escape(c) + r'(?:["”*]|\s*\()', text) or \
           re.search(r"\*\*" + re.escape(c) + r"\*\*", text):
            return c
    return ""

def parse_observations(path):
    lines = Path(path).read_text(errors="replace").splitlines()
    obs, cur_date = {}, None
    i = 0
    while i < len(lines):
        line = lines[i]
        dm = re.match(r"## (\d{4}-\d{2}-\d{2})\b", line)
        if dm: cur_date = dm.group(1)
        # Heading form: ### Observasi #79 — 2026-11-16 ±11:42 WIB ... / ## Obs #129 — ...
        hm = re.match(r"#{2,3} (?:Observasi|Obs) #(\d+) — (\d{4}-\d{2}-\d{2}) ±?(\d{2}):(\d{2})", line)
        # Bullet form: - Observasi #100 (..., dijawab Sayang 06:13 WIB, ...) / - Obs #242 (2026-12-07, jam nilai 07:00, dijawab 07:40)
        bm = re.match(r"- \*{0,2}(?:Observasi|Obs) #(\d+)\b(.*)", line)
        if hm or bm:
            oid = int((hm or bm).group(1))
            if hm:
                date, hh, mm = hm.group(2), hm.group(3), hm.group(4)
                body = [line]
                j = i + 1
                while j < len(lines) and not re.match(r"#{1,3} ", lines[j]) and j < i + 12:
                    body.append(lines[j]); j += 1
                text = "\n".join(body)
            else:
                rest = bm.group(2)
                text = line
                d2 = first(r"(\d{4}-\d{2}-\d{2})", rest)
                if not d2:
                    dm2 = re.search(r"\((\d{1,2}) (Nov|Des)\b", rest)
                    if dm2:
                        mon = {"Nov": "11", "Des": "12"}[dm2.group(2)]
                        d2 = f"2026-{mon}-{int(dm2.group(1)):02d}"
                date = d2 or cur_date
                t2 = re.search(r"dijawab(?: Sayang)? (?:pukul )?(\d{2}):(\d{2})", rest) or \
                     re.search(r"— (?:utama )?(\d{4}-\d{2}-\d{2}) (\d{2}):(\d{2})", rest) or \
                     re.search(r"jam nilai (\d{2}):(\d{2})", rest) or \
                     re.search(r"dilaporkan Sayang (\d{2}):(\d{2})", rest) or \
                     re.search(r"\((\d{2}):(\d{2})[,)]", rest)
                if t2 and len(t2.groups()) == 3:
                    t2 = type("M", (), {"group": lambda s, n, g=t2.groups(): g[n]})()
                hh, mm = (t2.group(1), t2.group(2)) if t2 else (None, None)
            if date and hh and oid not in obs:
                cond = find_condition(text)
                rain, lightning = label_of(cond, text)
                kind = "mini" if re.search(r"mini (PANAS|ANGIN)", line) else "utama"
                if kind == "mini": rain = lightning = ""
                obs[oid] = {"obs_id": oid, "timestamp": f"{date} {hh}:{mm}",
                            "condition": cond, "kind": kind,
                            "rain": rain, "lightning": lightning}
        i += 1
    return [obs[k] for k in sorted(obs)]

def write_csv(path, rows, fields):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader(); w.writerows(rows)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hourly", default=os.environ.get("WEATHER_HOURLY", str(DEF_HOURLY)))
    ap.add_argument("--calibration", default=os.environ.get("WEATHER_CALIBRATION", str(DEF_CAL)))
    ap.add_argument("--out", default=os.environ.get("WEATHER_OUT", "data"))
    a = ap.parse_args()
    hourly = parse_hourly(a.hourly)
    observations = parse_observations(a.calibration)
    feat_fields = list(hourly[0].keys()) if hourly else []
    obs_fields = ["obs_id", "timestamp", "condition", "kind", "rain", "lightning"]
    # Join: observation -> nearest previous hourly row (max 3h gap)
    joined = []
    times = [(datetime.strptime(r["timestamp"], "%Y-%m-%d %H:%M"), r) for r in hourly]
    for o in observations:
        if o["rain"] == "": continue
        ot = datetime.strptime(o["timestamp"], "%Y-%m-%d %H:%M")
        prev = [r for t, r in times if t <= ot and ot - t <= timedelta(hours=3)]
        if not prev: continue
        row = dict(prev[-1])
        row.update({"obs_id": o["obs_id"], "obs_timestamp": o["timestamp"],
                    "condition": o["condition"], "rain": o["rain"],
                    "lightning": o["lightning"]})
        joined.append(row)
    out = Path(a.out)
    write_csv(out / "hourly-features.csv", hourly, feat_fields)
    write_csv(out / "observations.csv", observations, obs_fields)
    write_csv(out / "dataset-v1.csv", joined,
              feat_fields + ["obs_id", "obs_timestamp", "condition", "rain", "lightning"])
    rain_n = sum(1 for o in observations if o["rain"] == 1)
    dry_n = sum(1 for o in observations if o["rain"] == 0)
    print(f"hourly-features.csv: {len(hourly)} rows "
          f"({hourly[0]['timestamp']} .. {hourly[-1]['timestamp']})" if hourly else "hourly: 0")
    print(f"observations.csv: {len(observations)} rows (rain={rain_n}, dry={dry_n}, "
          f"unlabelled/mini={len(observations)-rain_n-dry_n})")
    print(f"dataset-v1.csv: {len(joined)} joined rows "
          f"(rain={sum(1 for r in joined if r['rain']==1)}, dry={sum(1 for r in joined if r['rain']==0)})")

if __name__ == "__main__":
    main()
