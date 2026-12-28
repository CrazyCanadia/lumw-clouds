#!/usr/bin/env python3
"""Build compact live wind.json from NOAA GFS 1-degree GRIB2.

Pulls only four messages via the AWS Open Data .idx byte ranges:
  UGRD/VGRD at 250 mb (jet stream) and UGRD/VGRD at 10 m above ground.
No API key. Writes wind.json at the repository root on a 5-degree grid.

Grid layout (row-major, north to south, west to east):
  lat(i) = lat0 - i * dlat    i = 0 .. nlat-1
  lon(j) = lon0 + j * dlon    j = 0 .. nlon-1
  index  = i * nlon + j
Values are metres per second, rounded to 1 decimal.
"""
import json
import os
import sys
import urllib.request
from datetime import datetime, timedelta, timezone

import numpy as np

S3 = "https://noaa-gfs-bdp-pds.s3.amazonaws.com/gfs.{ymd}/{hh}/atmos/gfs.t{hh}z.pgrb2.1p00.f000"
NOMADS = (
    "https://nomads.ncep.noaa.gov/cgi-bin/filter_gfs_1p00.pl"
    "?file=gfs.t{hh}z.pgrb2.1p00.f000&lev_250_mb=on&lev_10_m_above_ground=on"
    "&var_UGRD=on&var_VGRD=on&dir=%2Fgfs.{ymd}%2F{hh}%2Fatmos"
)

DLAT = 5
DLON = 5
LAT0 = 90
LON0 = -180
NLAT = 37
NLON = 72

WANTED = (
    ("UGRD", "250 mb", "jetU"),
    ("VGRD", "250 mb", "jetV"),
    ("UGRD", "10 m above ground", "sfcU"),
    ("VGRD", "10 m above ground", "sfcV"),
)


def http_get(url, headers=None, timeout=60):
    req = urllib.request.Request(url, headers=headers or {"User-Agent": "lumw-clouds-wind"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def candidate_cycles(now=None):
    now = now or datetime.now(timezone.utc)
    # GFS analysis lands on S3 roughly 3.5 hours after the cycle time.
    start = now.replace(minute=0, second=0, microsecond=0)
    seen = []
    for back in range(0, 36):
        t = start - timedelta(hours=back)
        cycle_hour = (t.hour // 6) * 6
        cycle = t.replace(hour=cycle_hour)
        if cycle not in seen:
            seen.append(cycle)
    return seen


def parse_idx(text):
    rows = []
    for line in text.splitlines():
        parts = line.split(":")
        if len(parts) < 6:
            continue
        rows.append((int(parts[1]), parts[3], parts[4]))
    return rows


def fetch_s3_messages(cycle):
    ymd = cycle.strftime("%Y%m%d")
    hh = cycle.strftime("%H")
    base = S3.format(ymd=ymd, hh=hh)
    idx = http_get(base + ".idx").decode("utf-8", "replace")
    rows = parse_idx(idx)
    found = {}
    for i, (off, var, lev) in enumerate(rows):
        key = (var, lev)
        if key not in {(w[0], w[1]) for w in WANTED}:
            continue
        end = rows[i + 1][0] - 1 if i + 1 < len(rows) else ""
        rng = f"bytes={off}-{end}"
        data = http_get(base, headers={"User-Agent": "lumw-clouds-wind", "Range": rng})
        if not data.startswith(b"GRIB"):
            raise RuntimeError(f"S3 range for {var} {lev} was not GRIB")
        found[key] = data
    missing = [f"{v}:{l}" for v, l, _ in WANTED if (v, l) not in found]
    if missing:
        raise RuntimeError("S3 idx missing " + ", ".join(missing))
    return found


def decode_message(data):
    import eccodes

    gid = eccodes.codes_new_from_message(data)
    try:
        ni = int(eccodes.codes_get(gid, "Ni"))
        nj = int(eccodes.codes_get(gid, "Nj"))
        lat1 = float(eccodes.codes_get(gid, "latitudeOfFirstGridPointInDegrees"))
        lon1 = float(eccodes.codes_get(gid, "longitudeOfFirstGridPointInDegrees"))
        di = float(eccodes.codes_get(gid, "iDirectionIncrementInDegrees"))
        dj = float(eccodes.codes_get(gid, "jDirectionIncrementInDegrees"))
        vals = np.asarray(eccodes.codes_get_values(gid), dtype=np.float64).reshape(nj, ni)
    finally:
        eccodes.codes_release(gid)
    return vals, lat1, lon1, di, dj


def sample_5deg(vals, lat1, lon1, di, dj):
    nj, ni = vals.shape
    lats = lat1 + np.arange(nj) * (-dj if lat1 >= 0 else dj)
    # GFS 1p00 starts at lon 0 and increases eastward.
    lons = (lon1 + np.arange(ni) * di) % 360.0
    out = np.empty((NLAT, NLON), dtype=np.float64)
    for i in range(NLAT):
        lat = LAT0 - i * DLAT
        iy = int(np.argmin(np.abs(lats - lat)))
        for j in range(NLON):
            lon = LON0 + j * DLON
            lon360 = lon % 360.0
            ix = int(np.argmin(np.abs(((lons - lon360 + 180.0) % 360.0) - 180.0)))
            out[i, j] = vals[iy, ix]
    return out


def split_grib_messages(blob):
    msgs = []
    pos = 0
    while True:
        start = blob.find(b"GRIB", pos)
        if start < 0:
            break
        if start + 16 > len(blob):
            break
        length = int.from_bytes(blob[start + 8:start + 16], "big")
        if length < 16 or start + length > len(blob):
            break
        msgs.append(blob[start:start + length])
        pos = start + length
    return msgs


def fetch_nomads_messages(cycle):
    import eccodes

    ymd = cycle.strftime("%Y%m%d")
    hh = cycle.strftime("%H")
    blob = http_get(NOMADS.format(ymd=ymd, hh=hh), timeout=90)
    if not blob.startswith(b"GRIB"):
        raise RuntimeError("NOMADS response was not GRIB")
    found = {}
    for msg in split_grib_messages(blob):
        gid = eccodes.codes_new_from_message(msg)
        try:
            short = eccodes.codes_get(gid, "shortName")
            level = int(eccodes.codes_get(gid, "level"))
            typ = eccodes.codes_get(gid, "typeOfLevel")
        finally:
            eccodes.codes_release(gid)
        if short in ("u", "v") and typ == "isobaricInhPa" and level == 250:
            found[("UGRD" if short == "u" else "VGRD", "250 mb")] = msg
        elif short in ("10u", "10v") and level == 10:
            found[("UGRD" if short == "10u" else "VGRD", "10 m above ground")] = msg
    missing = [f"{v}:{l}" for v, l, _ in WANTED if (v, l) not in found]
    if missing:
        raise RuntimeError("NOMADS missing " + ", ".join(missing))
    return found


def existing_time(path):
    if not os.path.exists(path):
        return None
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        return data.get("t")
    except Exception:
        return None


def build(messages, cycle):
    arrays = {}
    for var, lev, name in WANTED:
        vals, lat1, lon1, di, dj = decode_message(messages[(var, lev)])
        arrays[name] = sample_5deg(vals, lat1, lon1, di, dj)
    payload = {
        "t": cycle.strftime("%Y-%m-%dT%H:00:00Z"),
        "source": "NOAA GFS 250hPa + 10m",
        "dlat": DLAT,
        "dlon": DLON,
        "nlat": NLAT,
        "nlon": NLON,
        "lat0": LAT0,
        "lon0": LON0,
    }
    for name in ("jetU", "jetV", "sfcU", "sfcV"):
        payload[name] = [round(float(v), 1) for v in arrays[name].reshape(-1)]
    return payload, arrays


def speed_stats(arrays):
    jet = np.hypot(arrays["jetU"], arrays["jetV"])
    sfc = np.hypot(arrays["sfcU"], arrays["sfcV"])
    return float(jet.max()), float(sfc.max()), float(jet.mean()), float(sfc.mean())


ARCHIVE_DIR = "wind"
INDEX_PATH = "wind_index.json"
KEEP_DAYS = 30


def cycle_name(cycle):
    return cycle.strftime("%Y%m%d_%H00.json")


def cycle_stamp(cycle):
    return cycle.strftime("%Y-%m-%dT%H:00:00Z")


def write_json(path, payload, compact=True):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        if compact:
            json.dump(payload, f, separators=(",", ":"))
        else:
            json.dump(payload, f, indent=2)
        f.write("\n")
    os.replace(tmp, path)


def archive_payload(payload):
    stamp = payload.get("t")
    if not stamp:
        return
    try:
        cycle = datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except Exception:
        return
    os.makedirs(ARCHIVE_DIR, exist_ok=True)
    path = os.path.join(ARCHIVE_DIR, cycle_name(cycle))
    if os.path.exists(path) and os.path.getsize(path) > 1000:
        return
    write_json(path, payload, compact=True)
    print("archived", path)


def load_latest_payload(path):
    if not os.path.exists(path):
        return None
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def fetch_cycle_payload(cycle, errors):
    stamp = cycle_stamp(cycle)
    messages = None
    source = None
    try:
        messages = fetch_s3_messages(cycle)
        source = "AWS Open Data"
    except Exception as exc:
        errors.append(f"S3 {stamp}: {exc}")
        try:
            messages = fetch_nomads_messages(cycle)
            source = "NOMADS"
        except Exception as exc2:
            errors.append(f"NOMADS {stamp}: {exc2}")
            return None, None
    try:
        payload, arrays = build(messages, cycle)
    except Exception as exc:
        errors.append(f"decode {stamp}: {exc}")
        return None, None
    jet_max, sfc_max, jet_mean, sfc_mean = speed_stats(arrays)
    if jet_max < 20 or sfc_max < 5:
        errors.append(f"implausible speeds at {stamp}: jet {jet_max:.1f} sfc {sfc_max:.1f}")
        return None, None
    return payload, (source, jet_max, sfc_max, jet_mean, sfc_mean)


def six_hourly_cycles(days, now=None):
    now = now or datetime.now(timezone.utc)
    # Newest published-looking cycle first is not required; return chronological.
    hour = (now.hour // 6) * 6
    latest = now.replace(minute=0, second=0, microsecond=0, hour=hour)
    start = now - timedelta(days=days)
    cycles = []
    t = latest
    while t >= start:
        cycles.append(t)
        t -= timedelta(hours=6)
    cycles.sort()
    return cycles


def refresh_wind_archive(days=KEEP_DAYS):
    """Fill missing 6-hourly frames, prune older than KEEP_DAYS, rewrite wind_index.json."""
    os.makedirs(ARCHIVE_DIR, exist_ok=True)
    errors = []
    wanted = six_hourly_cycles(days)
    fetched = 0
    now = datetime.now(timezone.utc)
    for cycle in wanted:
        path = os.path.join(ARCHIVE_DIR, cycle_name(cycle))
        if os.path.exists(path) and os.path.getsize(path) > 1000:
            continue
        # Analysis usually appears about 3.5 hours after the cycle. Don't stall on a cycle that is not out yet.
        if cycle > now - timedelta(hours=3):
            continue
        payload, _meta = fetch_cycle_payload(cycle, errors)
        if payload is None:
            continue
        write_json(path, payload, compact=True)
        fetched += 1
        print("archived", path)

    cutoff = datetime.now(timezone.utc) - timedelta(days=KEEP_DAYS)
    frames = []
    for name in sorted(os.listdir(ARCHIVE_DIR)):
        if not name.endswith(".json") or len(name) < 13:
            continue
        try:
            t = datetime.strptime(name[:13], "%Y%m%d_%H%M").replace(tzinfo=timezone.utc)
        except Exception:
            continue
        if t < cutoff:
            os.remove(os.path.join(ARCHIVE_DIR, name))
            print("pruned", name)
            continue
        frames.append((t, name))

    index = {
        "updatedUtc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "count": len(frames),
        "frames": [
            {"t": t.strftime("%Y-%m-%dT%H:%M:%SZ"), "url": "wind/" + name}
            for t, name in frames
        ],
    }
    write_json(INDEX_PATH, index, compact=False)
    print(f"wind_index.json frames: {len(frames)} (fetched {fetched} this run)")
    for err in errors[:8]:
        print(" ", err)
    return len(frames)


def main():
    out = os.environ.get("WIND_OUT", "wind.json")
    previous = existing_time(out)
    errors = []
    for cycle in candidate_cycles():
        stamp = cycle.strftime("%Y-%m-%dT%H:00:00Z")
        if previous == stamp and os.path.getsize(out) > 1000:
            print("wind.json already current:", stamp)
            payload = load_latest_payload(out)
            if payload:
                archive_payload(payload)
            try:
                refresh_wind_archive()
            except Exception as exc:
                print("wind archive skipped:", exc)
            return 0
        messages = None
        source = None
        try:
            messages = fetch_s3_messages(cycle)
            source = "AWS Open Data"
        except Exception as exc:
            errors.append(f"S3 {stamp}: {exc}")
            try:
                messages = fetch_nomads_messages(cycle)
                source = "NOMADS"
            except Exception as exc2:
                errors.append(f"NOMADS {stamp}: {exc2}")
                continue
        try:
            payload, arrays = build(messages, cycle)
        except Exception as exc:
            errors.append(f"decode {stamp}: {exc}")
            continue
        jet_max, sfc_max, jet_mean, sfc_mean = speed_stats(arrays)
        if jet_max < 20 or sfc_max < 5:
            errors.append(f"implausible speeds at {stamp}: jet {jet_max:.1f} sfc {sfc_max:.1f}")
            continue
        write_json(out, payload, compact=True)
        archive_payload(payload)
        print(
            f"wrote {out} cycle {stamp} via {source} "
            f"bytes {os.path.getsize(out)} "
            f"jetMax {jet_max:.1f} m/s sfcMax {sfc_max:.1f} m/s "
            f"jetMean {jet_mean:.1f} sfcMean {sfc_mean:.1f}"
        )
        try:
            refresh_wind_archive()
        except Exception as exc:
            print("wind archive skipped:", exc)
        return 0
    print("wind update skipped; keeping previous wind.json" if previous else "wind update failed; no previous wind.json")
    for err in errors[:8]:
        print(" ", err)
    payload = load_latest_payload(out)
    if payload:
        try:
            archive_payload(payload)
        except Exception as exc:
            print("could not archive previous wind.json:", exc)
    try:
        refresh_wind_archive()
    except Exception as exc:
        print("wind archive skipped:", exc)
    # Never fail the cloud/radar workflow.
    return 0


if __name__ == "__main__":
    sys.exit(main())
