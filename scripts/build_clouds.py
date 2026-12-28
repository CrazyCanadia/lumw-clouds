#!/usr/bin/env python3
"""Build hourly 2048x1024 global infrared cloud frames for Light Up My World.

Composites NASA GIBS geostationary clean infrared (GOES-East, GOES-West, Himawari)
with EUMETSAT Meteosat IR (0 degree and Indian Ocean) into white-cloud-on-black
equirectangular JPEGs named frames/YYYYMMDD_HHMM.jpg.
"""
import io
import os
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import numpy as np
from PIL import Image, ImageFilter

W, H = 2048, 1024
JPEG_QUALITY = 76

GIBS = (
    "https://gibs.earthdata.nasa.gov/wms/epsg4326/best/wms.cgi"
    "?SERVICE=WMS&REQUEST=GetMap&VERSION=1.3.0&LAYERS={layer}&STYLES=&FORMAT=image/png"
    "&TRANSPARENT=true&HEIGHT=1024&WIDTH=2048&CRS=EPSG:4326&BBOX=-90,-180,90,180&TIME={time}"
)
EUM = (
    "https://view.eumetsat.int/geoserver/wms?service=WMS&version=1.3.0&request=GetMap"
    "&layers={layer}&styles=&format=image/png&transparent=true&crs=EPSG:4326"
    "&bbox=-90,-180,90,180&width=2048&height=1024&time={time}"
)

# NASA GIBS Clean Longwave Infrared Window Band colormap: RGB -> brightness temperature (C).
PALETTE = np.array([
(255,255,255,-91.60),
(127,0,127,-90.60),
(140,13,135,-89.60),
(153,25,142,-88.60),
(165,38,150,-87.60),
(178,51,157,-86.60),
(191,64,165,-85.60),
(204,76,173,-84.60),
(217,89,180,-83.60),
(229,102,188,-82.60),
(242,114,195,-81.60),
(255,127,203,-80.60),
(230,230,230,-79.60),
(204,204,204,-78.60),
(177,177,177,-77.60),
(155,155,155,-76.60),
(129,129,129,-75.60),
(102,102,102,-74.60),
(76,76,76,-73.60),
(54,54,54,-72.60),
(27,27,27,-71.60),
(5,5,5,-70.60),
(26,0,0,-69.60),
(51,0,0,-68.60),
(77,0,0,-67.60),
(102,0,0,-66.60),
(128,0,0,-65.60),
(153,0,0,-64.60),
(179,0,0,-63.60),
(204,0,0,-62.60),
(230,0,0,-61.60),
(255,0,0,-60.60),
(255,26,0,-59.60),
(255,51,0,-58.60),
(255,77,0,-57.60),
(255,102,0,-56.60),
(255,128,0,-55.60),
(255,153,0,-54.60),
(255,179,0,-53.60),
(255,204,0,-52.60),
(255,230,0,-51.60),
(255,255,0,-50.60),
(230,255,0,-49.60),
(204,255,0,-48.60),
(179,255,0,-47.60),
(153,255,0,-46.60),
(128,255,0,-45.60),
(102,255,0,-44.60),
(77,255,0,-43.60),
(51,255,0,-42.60),
(26,255,0,-41.60),
(0,255,0,-40.60),
(0,234,10,-39.60),
(0,212,19,-38.60),
(0,191,29,-37.60),
(0,170,38,-36.60),
(0,149,48,-35.60),
(0,128,58,-34.60),
(0,106,67,-33.60),
(0,85,77,-32.60),
(0,64,86,-31.60),
(0,42,96,-30.85),
(0,21,105,-30.35),
(0,0,115,-29.85),
(0,0,125,-29.35),
(0,13,122,-28.85),
(0,26,129,-28.35),
(0,38,136,-27.85),
(0,51,143,-27.35),
(0,64,150,-26.85),
(0,76,157,-26.35),
(0,89,164,-25.85),
(0,102,171,-25.35),
(0,115,178,-24.85),
(0,128,185,-24.35),
(0,140,192,-23.85),
(0,153,199,-23.35),
(0,166,206,-22.85),
(0,178,213,-22.35),
(0,191,220,-21.85),
(0,204,227,-21.35),
(0,217,234,-20.85),
(0,230,241,-20.35),
(0,242,248,-19.85),
(0,255,255,-19.35),
(197,197,197,-18.85),
(196,196,196,-18.35),
(194,194,194,-17.85),
(193,193,193,-17.35),
(192,192,192,-16.85),
(191,191,191,-16.35),
(189,189,189,-15.85),
(188,188,188,-15.35),
(187,187,187,-14.85),
(185,185,185,-14.35),
(184,184,184,-13.85),
(183,183,183,-13.35),
(181,181,181,-12.85),
(180,180,180,-12.35),
(179,179,179,-11.85),
(178,178,178,-11.35),
(176,176,176,-10.85),
(175,175,175,-10.35),
(174,174,174,-9.85),
(172,172,172,-9.35),
(171,171,171,-8.85),
(170,170,170,-8.35),
(169,169,169,-7.85),
(167,167,167,-7.35),
(166,166,166,-6.85),
(165,165,165,-6.35),
(163,163,163,-5.85),
(162,162,162,-5.35),
(161,161,161,-4.85),
(159,159,159,-4.35),
(158,158,158,-3.85),
(157,157,157,-3.35),
(156,156,156,-2.85),
(154,154,154,-2.35),
(153,153,153,-1.85),
(152,152,152,-1.35),
(150,150,150,-0.85),
(149,149,149,-0.35),
(148,148,148,0.15),
(147,147,147,0.65),
(145,145,145,1.15),
(144,144,144,1.65),
(143,143,143,2.15),
(141,141,141,2.65),
(140,140,140,3.15),
(139,139,139,3.65),
(138,138,138,4.15),
(136,136,136,4.65),
(135,135,135,5.15),
(134,134,134,5.65),
(132,132,132,6.15),
(131,131,131,6.65),
(130,130,130,7.15),
(128,128,128,7.65),
(127,127,127,8.15),
(126,126,126,8.65),
(125,125,125,9.15),
(123,123,123,9.65),
(122,122,122,10.15),
(121,121,121,10.65),
(119,119,119,11.15),
(118,118,118,11.65),
(117,117,117,12.15),
(116,116,116,12.65),
(114,114,114,13.15),
(113,113,113,13.65),
(112,112,112,14.15),
(110,110,110,14.65),
(109,109,109,15.15),
(108,108,108,15.65),
(106,106,106,16.15),
(105,105,105,16.65),
(104,104,104,17.15),
(103,103,103,17.65),
(101,101,101,18.15),
(100,100,100,18.65),
(99,99,99,19.15),
(97,97,97,19.65),
(96,96,96,20.15),
(95,95,95,20.65),
(94,94,94,21.15),
(92,92,92,21.65),
(91,91,91,22.15),
(90,90,90,22.65),
(88,88,88,23.15),
(87,87,87,23.65),
(86,86,86,24.15),
(84,84,84,24.65),
(83,83,83,25.15),
(82,82,82,25.65),
(81,81,81,26.15),
(79,79,79,26.65),
(78,78,78,27.15),
(77,77,77,27.65),
(75,75,75,28.15),
(74,74,74,28.65),
(73,73,73,29.15),
(72,72,72,29.65),
(70,70,70,30.15),
(69,69,69,30.65),
(68,68,68,31.15),
(66,66,66,31.65),
(65,65,65,32.15),
(64,64,64,32.65),
(62,62,62,33.15),
(61,61,61,33.65),
(60,60,60,34.15),
(59,59,59,34.65),
(57,57,57,35.15),
(56,56,56,35.65),
(55,55,55,36.15),
(53,53,53,36.65),
(52,52,52,37.15),
(51,51,51,37.65),
(50,50,50,38.15),
(48,48,48,38.65),
(47,47,47,39.15),
(46,46,46,39.65),
(44,44,44,40.15),
(43,43,43,40.65),
(42,42,42,41.15),
(41,41,41,41.65),
(39,39,39,42.15),
(38,38,38,42.65),
(37,37,37,43.15),
(35,35,35,43.65),
(34,34,34,44.15),
(33,33,33,44.65),
(31,31,31,45.15),
(30,30,30,45.65),
(29,29,29,46.15),
(28,28,28,46.65),
(26,26,26,47.15),
(25,25,25,47.65),
(24,24,24,48.15),
(22,22,22,48.65),
(21,21,21,49.15),
(20,20,20,49.65),
(19,19,19,50.15),
(17,17,17,50.65),
(16,16,16,51.15),
(15,15,15,51.65),
(13,13,13,52.15),
(12,12,12,52.65),
(11,11,11,53.15),
(9,9,9,53.65),
(8,8,8,54.15),
(7,7,7,54.65),
(6,6,6,55.15),
(4,4,4,55.65),
(3,3,3,56.15),
(2,2,2,56.65),
(1,1,1,56.90)
], dtype=np.float32)
PAL_RGB = PALETTE[:, :3]
PAL_TEMP = PALETTE[:, 3]

# EUMETSAT MSG IR10.8 grayscale -> brightness temperature (C),
# calibrated against decoded GOES-East in the Atlantic overlap.
MSG_GRAY = np.array([0, 16, 32, 48, 64, 80, 96, 112, 128, 144, 160, 176, 192, 208, 224, 240, 255], dtype=np.float32)
MSG_TEMP = np.array([24, 20, 15.5, 10.4, 6.0, 0.4, -6.5, -13.4, -21.6, -26.0, -30.4, -32.9, -36.0, -46.0, -54.8, -59.8, -65.0], dtype=np.float32)

SOURCES = [
    ("gibs", "GOES-East_ABI_Band13_Clean_Infrared", -75.2),
    ("gibs", "GOES-West_ABI_Band13_Clean_Infrared", -137.0),
    ("gibs", "Himawari_AHI_Band13_Clean_Infrared", 140.7),
    ("eum", "msg_fes:ir108", 0.0),
    ("eum", "msg_iodc:ir108", 45.5),
]

lon = (np.arange(W) + 0.5) / W * 360.0 - 180.0
lat = 90.0 - (np.arange(H) + 0.5) / H * 180.0
LON, LAT = np.meshgrid(lon, lat)


def fetch(url, retries=3):
    last = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "lumw-clouds-archive"})
            with urllib.request.urlopen(req, timeout=90) as resp:
                data = resp.read()
                ctype = resp.headers.get("Content-Type", "")
            if data.startswith(b"\x89PNG"):
                return data
            last = RuntimeError(f"not png ({ctype}): {data[:160]!r}")
        except Exception as exc:
            last = exc
    raise last


def view_weight(sublon, alpha, good=68.0, fade=86.0):
    dlon = np.deg2rad(LON - sublon)
    lat1 = np.deg2rad(LAT)
    cosc = np.cos(lat1) * np.cos(dlon)
    c = np.arccos(np.clip(cosc, -1.0, 1.0))
    re, rs = 6371.0, 42164.0
    zen = np.rad2deg(np.arctan2(np.sin(c), np.cos(c) - re / rs))
    w = np.clip((fade - zen) / (fade - good), 0.0, 1.0)
    w = w * w * (3.0 - 2.0 * w)
    w = w * np.clip((alpha - 0.15) / 0.70, 0.0, 1.0)
    return w.astype(np.float32)


def has_dropped_swath(data):
    """True when a GIBS geostationary scan contains a dropped-swath fill.

    NASA GIBS paints missing GOES scan swaths as long, flat, near-white
    horizontal bands. Real cold cloud tops can be bright, but they are not
    stacked into a thick rectangular band of nearly identical white pixels.
    """
    im = Image.open(io.BytesIO(data)).convert("RGBA")
    a = np.asarray(im)
    rgb = a[..., :3].astype(np.int16)
    alpha = a[..., 3]
    white = (
        (rgb[..., 0] >= 245)
        & (rgb[..., 1] >= 245)
        & (rgb[..., 2] >= 245)
        & (alpha > 180)
    )
    rows = []
    for y in range(white.shape[0]):
        row = white[y]
        best = cur = 0
        for v in row:
            if v:
                cur += 1
                if cur > best:
                    best = cur
            else:
                cur = 0
        # A swath can cross the dateline and continue on the opposite edge.
        if row[0] and row[-1]:
            left = 0
            for v in row:
                if v:
                    left += 1
                else:
                    break
            right = 0
            for v in row[::-1]:
                if v:
                    right += 1
                else:
                    break
            best = max(best, left + right)
        if best >= 160:
            rows.append(y)
    if not rows:
        return False
    start = prev = rows[0]
    groups = []
    for y in rows[1:]:
        if y <= prev + 2:
            prev = y
        else:
            groups.append((start, prev))
            start = prev = y
    groups.append((start, prev))
    for y0, y1 in groups:
        if (y1 - y0 + 1) >= 12:
            return True
    return False


def decode_gibs(data):
    im = Image.open(io.BytesIO(data)).convert("RGBA")
    a = np.asarray(im)
    rgb = a[..., :3].astype(np.float32)
    alpha = a[..., 3].astype(np.float32) / 255.0
    flat = rgb.reshape(-1, 3)
    cols, inv = np.unique(flat, axis=0, return_inverse=True)
    idx = np.empty(len(cols), dtype=np.int32)
    gray = (np.abs(cols[:, 0] - cols[:, 1]) <= 4) & (np.abs(cols[:, 1] - cols[:, 2]) <= 4)
    cold_gray = gray & (cols[:, 0] >= 200)
    warm_gray = gray & ~cold_gray
    colored = ~gray
    for i, c in enumerate(cols):
        if warm_gray[i]:
            pal = PAL_RGB[85:]
            idx[i] = 85 + int(np.abs(pal - c).sum(axis=1).argmin())
        elif cold_gray[i]:
            pal = PAL_RGB[:22]
            idx[i] = int(np.abs(pal - c).sum(axis=1).argmin())
        elif colored[i]:
            pal = PAL_RGB[:85]
            idx[i] = int(np.abs(pal - c).sum(axis=1).argmin())
        else:
            idx[i] = int(np.abs(PAL_RGB - c).sum(axis=1).argmin())
    temp = PAL_TEMP[idx][inv].reshape(a.shape[0], a.shape[1])
    tu = np.clip((temp + 100.0) / 160.0 * 255.0, 0, 255).astype(np.uint8)
    med = np.asarray(Image.fromarray(tu).filter(ImageFilter.MedianFilter(3))).astype(np.float32)
    temp = med / 255.0 * 160.0 - 100.0
    return temp, alpha


def decode_msg(data):
    im = Image.open(io.BytesIO(data)).convert("RGBA")
    a = np.asarray(im).astype(np.float32)
    temp = np.interp(a[..., 0], MSG_GRAY, MSG_TEMP).astype(np.float32)
    alpha = a[..., 3] / 255.0
    return temp, alpha


def _decode(kind, data):
    if kind == "gibs":
        return decode_gibs(data)
    return decode_msg(data)


def _candidate_times(time_iso):
    base = datetime.strptime(time_iso, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    # Prefer the requested hour, then the nearest 10-minute scans if that scan is blank.
    offsets = [0, -10, 10, -20, 20]
    return [(base + timedelta(minutes=m)).strftime("%Y-%m-%dT%H:%M:%SZ") for m in offsets]



def clear_sky_baseline(time_iso):
    """Latitude- and season-aware clear-sky IR temperature (C).

    Equatorial clear sky stays near +10 C. In the winter hemisphere the
    baseline drops smoothly toward about -18 C at 55 degrees and about
    -24 C at 65 degrees and poleward, so frozen clear ground is not painted
    as cloud. The summer hemisphere keeps the warm baseline.
    """
    when = datetime.strptime(time_iso, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    day = when.timetuple().tm_yday
    decl = 23.44 * np.sin(np.deg2rad(360.0 / 365.0 * (day - 81)))
    winter_north = float(np.clip(-decl / 23.44, 0.0, 1.0))
    winter_south = float(np.clip(decl / 23.44, 0.0, 1.0))

    def ramp(x):
        t = np.clip((x - 20.0) / (66.0 - 20.0), 0.0, 1.0)
        return t * t * (3.0 - 2.0 * t)

    drop = 34.0 * (winter_north * ramp(LAT) + winter_south * ramp(-LAT))
    return (10.0 - drop).astype(np.float32)


def composite(time_iso):
    def one(spec):
        kind, layer, sub = spec
        last = None
        for candidate in _candidate_times(time_iso):
            url = (GIBS if kind == "gibs" else EUM).format(layer=layer, time=candidate)
            try:
                data = fetch(url)
                if kind == "gibs" and has_dropped_swath(data):
                    last = RuntimeError(f"{layer} dropped scan swath at {candidate}")
                    print(f"swath: {layer} {candidate} rejected")
                    continue
                temp, alpha = _decode(kind, data)
            except Exception as exc:
                last = exc
                continue
            weight = view_weight(sub, alpha)
            covered = float((weight > 0.05).mean())
            if covered < 0.08:
                last = RuntimeError(f"{layer} coverage too small ({covered:.3f}) at {candidate}")
                continue
            if candidate != time_iso:
                print(f"fallback: {layer} {time_iso} -> {candidate}")
            return layer, temp, weight
        raise last or RuntimeError(f"{layer} unavailable at {time_iso}")

    with ThreadPoolExecutor(max_workers=5) as pool:
        layers = list(pool.map(one, SOURCES))

    num = np.zeros((H, W), np.float32)
    den = np.zeros((H, W), np.float32)
    for _, temp, weight in layers:
        num += temp * weight
        den += weight
    temp = np.where(den > 1e-4, num / np.maximum(den, 1e-4), 40.0)
    cover = np.clip(den / 0.35, 0.0, 1.0)
    baseline = clear_sky_baseline(time_iso)
    cloud = np.clip((baseline - temp) / (baseline - (-62.0)), 0.0, 1.0)
    cloud = np.power(cloud, 1.25) * cover
    img = (np.clip(cloud, 0.0, 1.0) * 255.0).astype(np.uint8)
    # Require broad coverage across longitudes in the tropics/mid-latitudes.
    mid = cover[int(H * 0.25):int(H * 0.75)]
    lon_ok = float(((mid > 0.35).mean(axis=0) > 0.5).mean())
    if lon_ok < 0.95:
        raise RuntimeError(f"incomplete longitude coverage {lon_ok:.3f} at {time_iso}")
    if float(img.mean()) < 4.0:
        raise RuntimeError(f"frame too dark at {time_iso}")
    return img


def hour_slots(hours, now=None):
    now = now or datetime.now(timezone.utc)
    # Geostationary IR is typically published within about an hour.
    end = now.replace(minute=0, second=0, microsecond=0) - timedelta(hours=1)
    return [end - timedelta(hours=i) for i in range(hours)]


def main():
    hours = int(os.environ.get("BACKFILL_HOURS", "6"))
    hours = max(1, min(hours, 168))
    os.makedirs("frames", exist_ok=True)
    slots = hour_slots(hours)
    saved = 0
    failed = 0
    for slot in slots:
        name = slot.strftime("%Y%m%d_%H%M") + ".jpg"
        path = os.path.join("frames", name)
        force = os.environ.get("FORCE_REBUILD", "").strip() in ("1", "true", "yes")
        if not force and os.path.exists(path) and os.path.getsize(path) > 20000:
            print("exists:", name)
            continue
        stamp = slot.strftime("%Y-%m-%dT%H:00:00Z")
        try:
            img = composite(stamp)
        except Exception as exc:
            failed += 1
            print("skip:", name, exc)
            continue
        Image.fromarray(img, mode="L").save(path, quality=JPEG_QUALITY, optimize=True)
        saved += 1
        print("saved:", name, os.path.getsize(path))
    print("cloud frames saved:", saved, "failed:", failed)
    if saved == 0 and failed == len(slots):
        sys.exit(1)


if __name__ == "__main__":
    main()
