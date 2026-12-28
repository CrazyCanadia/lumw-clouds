# lumw-clouds

Rolling 30-day satellite archive for **Light Up My World**.

## Hourly 2K satellite clouds

Every hour a GitHub Actions workflow builds a `2048 × 1024` global infrared cloud composite and saves missing hourly slots as `frames/YYYYMMDD_HHMM.jpg` (UTC). Scheduled runs fill any missing hour in the last 6 hours. A manual run can backfill further with `backfill_hours` (default 72).

Each frame is a blend of:

- NASA GIBS `GOES-East_ABI_Band13_Clean_Infrared` (Americas and the Atlantic)
- NASA GIBS `GOES-West_ABI_Band13_Clean_Infrared` (Pacific and western Americas)
- NASA GIBS `Himawari_AHI_Band13_Clean_Infrared` (Asia, Australia, and the western Pacific)
- EUMETSAT `msg_fes:ir108` (Europe and Africa)
- EUMETSAT `msg_iodc:ir108` (Indian Ocean)

Cold high clouds are stored as white and clear warm surfaces as black, so the globe shader can use brightness as cloud opacity. Satellite disks are feathered by viewing angle, and the polar caps beyond geostationary coverage fade softly to black. Frames older than 30 days are pruned (at most the 240 newest are kept).

- [`index.json`](index.json) lists every stored cloud frame, oldest to newest, with its UTC time and path.
- [`latest.jpg`](latest.jpg) is the newest cloud frame.

Example: <https://crazycanadia.github.io/lumw-clouds/index.json>

## 30-minute NASA GIBS IMERG radar

The same hourly workflow also checks the last 12 hours of 30-minute UTC slots (`:00` and `:30`) of NASA GIBS `IMERG_Precipitation_Rate_30min` global precipitation, starting about 5 hours before the current time because IMERG is published with a delay of roughly 5–6 hours. A manual run can backfill up to 30 days with `radar_backfill_days` (default 30). Each new slot is saved as `radar/YYYYMMDD_HHMM.png` (`1024 × 512` transparent PNG). Empty or blank images are skipped. Frames older than 30 days are pruned (at most the 1440 newest are kept).

- [`radar_index.json`](radar_index.json) lists every stored radar frame, oldest to newest, with its UTC time and path.

Example: <https://crazycanadia.github.io/lumw-clouds/radar_index.json>

## Source and attribution

Cloud imagery is composited from NOAA GOES and JMA Himawari infrared served by [NASA GIBS](https://nasa-gibs.github.io/gibs-api-docs/), plus EUMETSAT Meteosat SEVIRI infrared served by [EUMETView](https://view.eumetsat.int/).

Radar imagery is NASA GIBS IMERG precipitation (NASA Global Precipitation Measurement mission), served by the [NASA GIBS](https://nasa-gibs.github.io/gibs-api-docs/) WMS.
