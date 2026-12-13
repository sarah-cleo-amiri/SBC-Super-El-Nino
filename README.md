<p align="center">
  <a href="https://sarah-cleo.github.io/SBC-Super-El-Nino/"><img src="assets/banner.png" width="100%" alt="Santa Barbara Channel Heat Trace Plot. Sea surface temperature and the 2026–27 super El Niño, shown as the Heat Trace Plot: one loop per year, January at the top, in NASA's blue, white and crimson colors."></a>
</p>

<p align="center">
  <a href="https://sarah-cleo.github.io/SBC-Super-El-Nino/"><img src="assets/button-dashboard.svg" height="52" alt="Open the live dashboard"></a>
  &nbsp;
  <a href="pipeline/"><img src="assets/button-code.svg" height="52" alt="Read the code"></a>
</p>

<p align="center"><b>Author:</b> Sarah Cleo Amiri · <a href="https://orcid.org/0009-0004-6469-5494">ORCID 0009-0004-6469-5494</a></p>

<p align="center"><sub>NOAA NDBC and Scripps CDIP buoys · marine heatwaves after Hobday et al. · refreshed every three hours</sub></p>

---

**Sea Surface Temperature (SST) & the 2026–27 “Super” El Niño: a live marine heatwave dashboard for the Santa Barbara Channel (SBC), built from NOAA buoy sea surface temperatures.**

**Live dashboard:** https://sarah-cleo.github.io/SBC-Super-El-Nino/

Each buoy's water temperature is measured against its own 1991–2020 normal, and its monthly departures are traced around the year as a **Heat Trace Plot**, one loop per year. The plot is adapted from NASA's Scientific Visualization Studio's [NASA Climate Spiral 1880–Present](https://svs.gsfc.nasa.gov/5190/) (SVS 5190) and Ed Hawkins's climate spiral. Marine heatwaves are detected following Hobday et al. (2016, 2018). A scheduled GitHub Action refreshes the data every three hours, so the page keeps up with the 2026 super El Niño and whatever comes after it.

This is not an official NOAA product.

## What's on the page

From top to bottom:

- **The headline**, computed from the data. When the Channel's warmest month of the past year beats every earlier month on record and most live buoys are in a marine heatwave, it reads "Off the charts…"; otherwise it describes the current state plainly.
- **Buoy filter**: the Channel average (the mean of the Channel buoys, each against its own normal) or any single buoy. The Heat Trace Plot, the 12-month chart and the event table follow the buoy you pick; the years switch (whole record or since 2014) applies to the Heat Trace Plot.
- **Heat Trace Plot**: monthly anomaly for the SBC (the mean of the Channel buoys' own anomalies) or one buoy, January at the top, running clockwise, farther out is warmer. White rings mark normal (0 °C) and +2 °C. A white outline hugs the plot's own shape, with the month names just outside it. The line is a smooth curve through the 3-month running mean, coloured with NASA's SVS 5190 colour bar. Press play to watch the years trace out; hover or open the table for each month's value.
- **The buoys right now**: a map (black ocean, pale turquoise land) with a dot per buoy coloured by today's departure from normal and a red ring for buoys in a marine heatwave, and a table of the latest reading, departure and heatwave category.
- **The last 12 months, day by day**: one bar per day, heatwave days coloured by category, other days grey above normal and light blue below. For a single buoy, a dashed line marks its heatwave threshold.
- **Heatwave days at every buoy, period by period**: tiles for each buoy and period (1980–96, 1997–98, 1999–2013, 2014–16, 2017–25, 2026 so far): the share of days in a marine heatwave, and the strongest category reached.
- **Strongest heatwaves**: the top events by cumulative intensity, with peak and cumulative heat in coloured pills, and downloads of the data (CSV and JSON).
- **Where things stand today**: today's anomaly, how many buoys are in a heatwave, the longest heatwave running, and recent record-warm days.
- **How this works, and who to thank**: data, method, caveats, credits and colour notes.

**Design.** Sizes follow Google's Material Design 3 type scale and chip specs: headline 34–57 px, section headers 24–28 px, body text 16–17 px, buttons 32 px tall with 14 px labels. Black page with dark rounded panels; headers in Fraunces (the headline in golden mustard `#f0c450`, section headers in Matplotlib's papaya whip `#ffefd5`), text in IBM Plex Sans, small print in IBM Plex Mono, golden accents `#f0c450`. The buoy buttons sit in three labelled groups (the Channel average, the buoys in the Channel, nearby buoys): the average in papaya whip, the buoys stepping along a rainbow cubehelix colour map (green through rose and lilac to pale aqua), and a check mark on the one shown. Each button's dot shows that buoy's departure from normal today, and a line under the buttons says what is shown. The Heat Trace Plot uses NASA's blue–white–crimson colour bar, measured from the SVS 5190 frame and stretched ×3, because a single stretch of ocean swings about three times wider than the global mean. Heatwave categories and the heat scale use warm steps from Roma, one of Fabio Crameri's Scientific colour maps.

## Files

```
index.html                               the dashboard (one self-contained page)
assets/                                  the banner and buttons on this page
data/channel.json                        built by the pipeline; the page reads this
data/monthly_anomalies.csv               monthly SST, anomaly, heatwave days, category per buoy
data/heatwave_events.csv                 every detected event (start, end, peak, intensity, category)
pipeline/build_data.py                   the data pipeline
pipeline/stations.json                   buoys, groups, baseline period, map label offsets
pipeline/requirements.txt                Python packages for the pipeline
.github/workflows/update-and-publish.yml refreshes data/ every 3 hours and publishes the site
LICENSE                                  MIT licence for the code
CITATION.cff                             how to cite this repository
.nojekyll                                tells GitHub Pages to serve the files as they are
```

## Publish it on GitHub Pages

1. **Create the repository** on GitHub, named `SBC-Super-El-Nino` so the address above works (any name is fine; the address becomes `https://sarah-cleo.github.io/<name>/`). Public repositories get GitHub Pages on every plan.
2. **Upload the files** with everything at the repository root, including the hidden `.github` folder and `.nojekyll`. GitHub Desktop or `git` keeps hidden files; if you drag and drop in the browser, check afterwards that `.github/workflows/update-and-publish.yml` is there.
3. **Settings → Pages → Build and deployment → Source: GitHub Actions.**
4. **Settings → Actions → General → Workflow permissions: Read and write permissions**, so the workflow can commit the refreshed data.
5. **Actions → Update buoy data and publish → Run workflow.** The first run takes a minute or two; the site then appears at the address above. After that it runs every 3 hours by itself, and again whenever you push a change.

If NOAA's servers are down during a run, the workflow still publishes the last good data. If GitHub ever pauses the scheduled runs after a long quiet spell, re-enable the workflow in the Actions tab.

**Why an Action, not live fetching in the browser?** NOAA's ERDDAP doesn't allow cross-site browser requests (no CORS header), so a page on github.io can't read it directly. The Action fetches the data on GitHub's servers, commits it and publishes the page with its own copy. An open page also checks for a newer copy every 30 minutes.

**Dashboard in a subfolder of a bigger repo?** Keep the workflow at the repo root (`.github/workflows/`) and set `DASH_DIR` in it to the subfolder's name.

## Run it locally

```bash
pip install -r pipeline/requirements.txt
python pipeline/build_data.py            # about 20 s: ERDDAP, NDBC files as backup
python -m http.server 8000               # then open http://localhost:8000
```

Open the page through a local server, as above, rather than double-clicking `index.html`: browsers block a page opened from a file from reading `data/channel.json`.

Options: `--source ndbc` skips ERDDAP and reads NDBC's own files (about 4 minutes; tested to give identical results); `--cache daily.csv.gz` saves the merged daily table; `--offline daily.csv.gz` rebuilds from it without network.

## Where the data come from

- **Primary:** NOAA NMFS SWFSC ERD's CoastWatch ERDDAP, dataset `cwwcNDBCMet` (NDBC standard meteorological data, 1970 to present). The pipeline asks ERDDAP for **daily means and daily counts computed on the server** (`orderByMean` / `orderByCount`), so every buoy and every year comes back in two requests.
- **Backup:** NDBC's own text files: `historical/stdmet/<id>h<year>.txt.gz`, the monthly files `stdmet/<Mon>/<id><code><year>.txt.gz` (code 1–9, a, b, c for Jan–Dec; the newest month is a plain `<id>.txt`), and `realtime2/<id>.txt` (last 45 days). The parser handles every vintage: 2-digit years before 1999, files with or without a minutes column, and header rows that list a TIDE column the data rows leave out.
- **The Nov 18, 2026 change at NOAA:** ERDDAP rebuilt `cwwcNDBCMet` with **uppercase variable names** (`wtmp` → `WTMP`, `wspd` → `WSPD`, and so on), so older scripts get *"Unrecognized variable"*. The pipeline looks the name up case-insensitively on each run, so a future rename won't break it. The same rebuild added `WSPU` / `WSPV` (eastward / northward wind) and station metadata fields.
- The `ndbc-api` package returned nothing for 46053 before 2007, though the buoy reports from 1994, and mixed 10-minute and hourly rows after 2015. ERDDAP avoids both problems.

**Buoys.** In the Channel: 46054 West Santa Barbara Channel and 46053 East Santa Barbara Channel (NOAA NDBC); 46218 Harvest, 46216 Goleta Point and 46217 Anacapa Passage (Scripps CDIP Waveriders). Outside the Channel: 46011 Point Arguello (NDBC name Santa Maria), 46069 South Santa Rosa Island and 46025 Santa Monica Basin (NOAA NDBC); 46251 Santa Cruz Island Basin (Scripps CDIP). Sensors sit within about 1.5 m of the surface.

### Using the data from a notebook

```python
import pandas as pd, urllib.parse
q = 'station,time,WTMP&station="46053"&WTMP!=NaN&orderByMean("station,time/1day")'
url = "https://coastwatch.pfeg.noaa.gov/erddap/tabledap/cwwcNDBCMet.csv?" + urllib.parse.quote(q, safe="&=,~")
daily = pd.read_csv(url, skiprows=[1], parse_dates=["time"])   # every day since 1994
```

For wind stress, ask for hourly `WSPD,WD` (or `WSPU,WSPV`) **without** `orderByMean`. Stress is quadratic in speed, so it should be computed from the hourly values and averaged afterwards.

Or read the finished products straight from the site: `data/monthly_anomalies.csv` and `data/heatwave_events.csv`.

## Method

Following Hobday et al. (2016) and Hobday et al. (2018):

- **Daily mean** of `WTMP` per UTC day from at least 6 readings. The current, incomplete UTC day is left out. Values outside 4–32 °C, and days more than 6 °C from a 15-day running median, are dropped. This caught one bad day each at 46053 (May 21, 2015) and 46011.
- **Normal and threshold**: for each day of the year, the mean and 90th percentile of the baseline years within ±5 days (an 11-day window), smoothed with a 31-day moving average. The baseline is **1991–2020**, clipped to each buoy's record (years with at least half their days). If a buoy has fewer than 5 such years, its whole record is used and flagged.
- **Marine heatwave**: 5 or more days above the threshold; events 2 days apart or less are joined; gaps of up to 3 missing days are interpolated for detection only.
- **Category**: peak anomaly ÷ (threshold − normal). 1× Moderate, 2× Strong, 3× Severe, 4× Extreme.
- **Monthly anomaly** (the Heat Trace Plot): the mean of the daily anomalies, for months with 10 or more good days. The SBC view averages the Channel buoys' own anomalies.
- **Heatwave tiles**: the share of days with data that fell in a heatwave, per buoy and period; tiles with data on fewer than half the days are greyed out. The SBC (any) row counts a day when at least one Channel buoy was in a heatwave.

**Checks run while building this:** the climatology agrees with an independent re-implementation to within 0.02 °C; monthly means match ERDDAP's own monthly averages; the NDBC-file path reproduces the ERDDAP path exactly (same days, same events, zero difference in monthly values); the output is identical under pandas 2.2 and 3.0. The November 2026 readings (about +7 °C) were checked against NOAA OISST satellite data, which showed +6.3 to +7.0 °C for the Channel on Nov 14, 2026.

### Read with care

- Buoys are single points on the map, and the Santa Barbara Channel's localized upwelling patterns and mesoscale oceanographic features may result in widely different readings spatially. This is especially poignant in Eastern vs. Western SBC gradients.
- The last 45 days are near-real-time data that have had less quality control than the archive.
- Short normals: 46251 Santa Cruz Island Basin (2014–2020, which includes the warm 2014–16 years, so its anomalies are understated); 46216 Goleta Point (2005–2016) and 46217 Anacapa Passage (2005–2018).
- 46216 Goleta Point stopped reporting on Oct 31, 2016; 46217 Anacapa Passage has had no temperature since May 12, 2019; 46011 Point Arguello went silent on Nov 23, 2026. They stay in the history, and the page marks their status.

## Adding a buoy

Add it to `pipeline/stations.json` (`id`, `name`, `short`, `group` = `channel` or `outer`, `lat`, `lon`, and a `label` offset for the map), then run the pipeline. The page picks up the station list from the data. The map covers 33.4–35.15 °N, 118.7–121.3 °W.

Good candidates: NOAA CO-OPS Santa Barbara 9411340 (Stearns Wharf), the SBC LTER kelp-forest moorings, and wind-driven upwelling from `WSPU` / `WSPV`.

## Credits and references

- **Heat Trace Plot**: adapted from NASA's Scientific Visualization Studio, *NASA Climate Spiral 1880–Present*, ID 5190. Released November 15, 2023; updated November 13, 2026. https://svs.gsfc.nasa.gov/5190/ · DOI: [10.5281/zenodo.15881696](https://doi.org/10.5281/zenodo.15881696). Visualizers: Mark SubbaRao (NASA/GSFC) and Ed Hawkins (National Centre for Atmospheric Science, University of Reading). Scientist: Gavin A. Schmidt (NASA/GSFC GISS). NASA asks that the item be credited to **NASA's Scientific Visualization Studio**. The climate spiral was popularized by Ed Hawkins in 2016 (https://www.climate-lab-book.ac.uk/spirals/). The drawing follows the p5.js [climate-spiral](https://github.com/ThomasErhel/climate-spiral) by Thomas Erhel, after Daniel Shiffman's Coding Train tutorial, used as a design reference only: this repository includes none of its code, and none of NASA's data or imagery.
- **Data**: NOAA National Data Buoy Center; Scripps Institution of Oceanography Coastal Data Information Program (46216, 46217, 46218, 46251); NOAA NMFS SWFSC ERD CoastWatch ERDDAP.
- Hobday, A.J. et al. (2016). A hierarchical approach to defining marine heatwaves. *Progress in Oceanography* 141, 227–238. https://doi.org/10.1016/j.pocean.2015.12.014
- Hobday, A.J. et al. (2018). Categorizing and naming marine heatwaves. *Oceanography* 31(2). https://doi.org/10.5670/oceanog.2018.205
- Chan, K.Y.K. et al. (2024). Coastal marine heatwaves in the Santa Barbara Channel: decadal trends and ecological implications. *Frontiers in Marine Science* 11:1476542. https://doi.org/10.3389/fmars.2024.1476542
- **Colour**: the Heat Trace Plot uses NASA SVS 5190's colour bar (measured from its published frame); heatwave categories and the heat scale use Roma, from Crameri, F. (2018). *Scientific colour maps*, version 9.0 (2026). Zenodo. https://doi.org/10.5281/zenodo.1243862 (MIT licence; values taken from the `cmcrameri` 2.0.2 package).
- The buoy buttons use cubehelix (Green, D.A. 2011, *Bulletin of the Astronomical Society of India* 39, 289–295), Matplotlib's classic settings (start 0.5, rotations −1.5) with hue 1.4, sampled from 0.30 to 0.93.
- **Type**: Fraunces, IBM Plex Sans and IBM Plex Mono (SIL Open Font License), served by Google Fonts.
- **Map**: Natural Earth 1:10m land (public domain), with Anacapa Island added by hand.
- **ENSO context**: WMO El Niño/La Niña Update (3 Dec 2026); NOAA CPC ENSO diagnostic discussion.

## Licence and citation

The code in this repository is released under the [MIT licence](LICENSE). The buoy observations belong to their providers, NOAA NDBC and Scripps CDIP, and are used under their open-data terms; please credit them when you reuse the data. To cite this dashboard, see [CITATION.cff](CITATION.cff) (GitHub shows a "Cite this repository" button for it).
