# lumw-clouds

Rolling 30-day archive of 2K global satellite cloud maps for **Light Up My World**.

Every 3 hours a GitHub Actions workflow downloads the latest `2048 × 1024` global satellite cloud composite and, if it changed, saves it as `frames/YYYYMMDD_HHMM.jpg` (UTC). Frames older than 30 days are pruned (at most the 240 newest are kept).

- [`index.json`](index.json) lists every stored frame, oldest to newest, with its UTC time and path.
- `frames/*.jpg` are the cloud maps themselves.

Example: <https://crazycanadia.github.io/lumw-clouds/index.json>

## Source and attribution

Cloud imagery comes from [clouds.matteason.co.uk](https://clouds.matteason.co.uk/), a global satellite cloud composite built from EUMETSAT, GOES (NOAA) and Himawari (JMA) imagery. Credit for the underlying data belongs to those agencies and to the composite's author.
