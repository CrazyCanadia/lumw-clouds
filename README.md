# lumw-clouds

Rolling 30-day satellite archive for **Light Up My World**.

## 3-hour 2K satellite clouds

Every hour a GitHub Actions workflow downloads the latest `2048 × 1024` global satellite cloud composite and, if it changed, saves it as `frames/YYYYMMDD_HHMM.jpg` (UTC). The source composite updates about every 3 hours, so unchanged downloads are skipped. Frames older than 30 days are pruned (at most the 240 newest are kept).

- [`index.json`](index.json) lists every stored cloud frame, oldest to newest, with its UTC time and path.

Example: <https://crazycanadia.github.io/lumw-clouds/index.json>

## 30-minute NASA GIBS IMERG radar

The same hourly workflow also checks the last 12 hours of 30-minute UTC slots (`:00` and `:30`) of NASA GIBS `IMERG_Precipitation_Rate_30min` global precipitation, starting about 5 hours before the current time because IMERG is published with a delay of roughly 5–6 hours. Each new slot is saved as `radar/YYYYMMDD_HHMM.png` (`1024 × 512` transparent PNG). Empty or blank images are skipped. Frames older than 30 days are pruned (at most the 1440 newest are kept).

- [`radar_index.json`](radar_index.json) lists every stored radar frame, oldest to newest, with its UTC time and path.

Example: <https://crazycanadia.github.io/lumw-clouds/radar_index.json>

## Source and attribution

Cloud imagery comes from [clouds.matteason.co.uk](https://clouds.matteason.co.uk/), a global satellite cloud composite built from EUMETSAT, GOES (NOAA) and Himawari (JMA) imagery. Credit for the underlying data belongs to those agencies and to the composite's author.

Radar imagery is NASA GIBS IMERG precipitation (NASA Global Precipitation Measurement mission), served by the [NASA GIBS](https://nasa-gibs.github.io/gibs-api-docs/) WMS.
