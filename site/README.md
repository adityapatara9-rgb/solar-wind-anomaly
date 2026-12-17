# Website

A scrolling story of the project. Plain HTML, CSS and JavaScript; all numbers and curves come from `data/*.json`, which Python writes from the saved results.

```bash
python export_site_data.py                        # refresh the data (run in the project folder)
python -m http.server 8601 --directory site       # preview at http://localhost:8601
```

Opening `index.html` directly does not work, because browsers block data files without a server.

To publish on GitHub Pages: push the repository, open Settings > Pages, choose "GitHub Actions" as the source and use the "Static HTML" workflow with `path: site`.

| File | Contents |
|---|---|
| `main.js` | page setup, numbers, scroll text; the title is `PROJECT_NAME` at the top |
| `core.js` | pinned scroll scenes, canvas helpers |
| `scenes.js` | Sun to Earth, magnetosphere, both detector explanations |
| `timeline.js` | 30-year chart and the buttons that fly into three storms |
| `live.js` | live panel: NOAA real-time data, the statistical detector and the Dst model in the browser, Isolation Forest from `data/live_ml.json` |
| `explorer.js` | interactive Plotly chart and event table |

## Where each explanation graph comes from

`export_site_data.py` writes all of them to `data/explainer_samples.json`. "Dataset" is `data/processed/omni_hourly_clean.csv`, "flags" is `results/flagged_hours.csv`. The script reruns the detectors to read z values, trees and scores, and stops if they do not reproduce the saved flags exactly.

| Graph | Source |
|---|---|
| Speed curve, 30-year median, normal zone, z value (September 2017) | Dataset |
| Average or middle? | Dataset, eight hours of 7 and 8 September 2017 |
| 27-day median | Dataset, same rolling median as the rejected 27-day detector |
| Flag! | Flags |
| Density histogram, before and after the logarithm | Dataset, all hours |
| Catching the jump (17 March 2015) | Dataset; the hour is the one found by the jump rule |
| Why do we need it? | Dataset and flags: 700 random unflagged hours and 13 May 2024, 21:00 |
| 20 questions, the race | A real scikit-learn Isolation Forest fitted to those 701 hours, with speed and temperature only so that it can be drawn |
| The forest, the score | The final 10-feature Isolation Forest (`src/ml_detector.py`) |
| No answer key | `data/catalogs/richardson_cane_icme.xlsx`, the days of 2024 |
| A fair match | Flags |
| From dots to events | Dataset, flags, `results/anomaly_catalogue.csv` |
| Right now | NOAA SWPC, fetched by the browser: `rtsw_wind_1m.json`, `rtsw_mag_1m.json` (last 24 hours) and `kyoto-dst.json`. Baselines from the dataset, in `data/live.json`. `data/live_ml.json` is written every hour by `step10_live.py` on GitHub and is not in the repository |
| 30 years of solar wind | Dataset and flags. Overview: daily mean of speed, density, temperature and field, daily minimum of Bz and Dst. After zooming in: every hour |

## Image credits

| File | Source |
|---|---|
| `sun.webp`, `sun-small.webp` | NASA/GSFC/SDO, 31 August 2012, [GSFC_20171208_Archive_e001661](https://images.nasa.gov/details/GSFC_20171208_Archive_e001661) |
| `sunspots.webp` | NASA/SDO and the HMI science team, 9 May 2024 |
| `coronal-hole.webp` | NASA/SDO and the AIA science team, 23 March 2023 |
| `flare.*` | NASA/SDO and the AIA science team, 14 May 2024, 131 Å, cropped, brightness evened out |
| `cme.*` | SOHO/LASCO C2 (ESA & NASA), 31 August 2012 |
| `earth.webp` | NASA/NOAA/GSFC, Blue Marble 2012, [GSFC_20171208_Archive_e001788](https://images.nasa.gov/details/GSFC_20171208_Archive_e001788) |
| `aurora.webp` | NASA, International Space Station, [iss072e159172](https://images.nasa.gov/details/iss072e159172) |

[SDO images are not copyrighted](https://sdo.gsfc.nasa.gov/data/rules.php) and NASA asks to be credited. Fonts (Space Grotesk, Inter, JetBrains Mono) use the SIL Open Font License. GSAP and Plotly.js are in `vendor/`.
