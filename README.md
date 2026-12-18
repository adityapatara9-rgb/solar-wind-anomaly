# Solar Wind Anomaly Detection

Finding unusual solar wind intervals in hourly OMNI data (1996–2026) with statistical and machine-learning methods, classifying them (ICME / HSS / SIR / shock) and checking which ones caused geomagnetic storms (Dst).

**Live website (HELIOSTORM):** https://adityapatara9-rgb.github.io/solar-wind-anomaly/

## Status

- [x] Data download, cleaning, exploratory analysis
- [x] Statistical detector (robust z-score + shock jump rule), validated against ICME catalogue and Dst storms
- [x] ML detector (Isolation Forest), comparison with the statistical one and with MCD / LOF / DBSCAN
- [x] Final combined detector on 1996–2026
- [x] Catalogue of 2301 anomalous intervals, classified (ICME / SIR / HSS) and linked to Dst
- [x] Case studies
- [x] Website (HELIOSTORM) with an interactive explorer
- [x] Live panel on the website: both detectors and the Dst model on NOAA real-time data
- [x] Report: [`report/HELIOSTORM_report.pdf`](report/HELIOSTORM_report.pdf)

## Main results

| Type | Intervals | With a storm (Dst < -50) | Expected by chance | With an intense storm (< -100) |
|---|---|---|---|---|
| ICME | 673 | 50 % | 10 % | 17.2 % |
| SIR | 629 | 25 % | 10 % | 2.1 % |
| HSS | 262 | 21 % | 9 % | 0.4 % |
| ICME candidate (not in the catalogue) | 12 | 25 % | 12 % | 8.3 % |
| Unclassified | 725 | 11 % | 9 % | 1.0 % |

The final detector catches 80 % of catalogue ICMEs, 79 % of storms and all 124 intense storms while flagging 10.5 % of hours. The 126 missed ICMEs are weak ones: median lowest Dst -22 nT, and only 1 of them reached -100 nT.

**Precision.** 43 % of the 2301 events overlap a catalogue ICME or a storm. Of the other 1305, 51 % are fast streams or SIRs, 16 % have an unusually weak field, 11 % came with a weak disturbance (Dst -30 to -50 nT) and 22 % (286, 12 % of all events) have no explanation (`results/unmatched_events.csv`).

**Why do only some ICMEs cause a storm?** Those with a storm (334) are 17 % faster than those without (337), but their field supplies energy to the magnetosphere for 10 hours instead of 1 (median hours with V × southward Bz above 0.49 mV/m). A physics model of Dst (O'Brien & McPherron 2000, published constants, driven by solar wind only) follows the observed Dst with correlation 0.84. It underestimates the largest storms: -259 instead of -406 nT in May 2024.

**Check against NASA's DONKI database (2010–2026).** 88 % of shocks with a speed jump above 100 km/s are found as shocks, but only 12 % of those below 25 km/s. Every NASA shock followed by an intense storm falls within 24 h of one of our anomalies. Four of our ICME candidates, which are not in the ICME catalogue, follow a shock that NASA links to a CME.

**Live panel.** The website section "Right now" (and `step10_live.py` in the terminal) runs both detectors and the Dst model, with the same baselines, trees and constants, on the last 24 hours of NOAA real-time data. Nothing is fitted to live data. The warning time is short, about an hour, because the wind is measured 1.5 million km before Earth. It is less accurate than the results above: the data is raw, the arrival time is estimated as distance / speed (OMNI uses a more careful method), the spacecraft disagree with each other, and the model underestimates big storms. Statistics and the Dst model run in the browser. Isolation Forest needs Python, so `.github/workflows/pages.yml` runs it every hour and publishes the result with the site, without a commit; the page shows when it last ran. GitHub can start a scheduled run late or skip it, and switches schedules off after 60 days without activity in the repository. How often the live version is right has not been measured.

## How it works

Solid arrows: the pipeline. Dotted arrows: validation with lists the detectors never see.

```mermaid
flowchart TD
    OMNI[("NASA OMNIWeb<br/>hourly 1996–2026")] --> S0["step0 download"]
    S0 --> S1["step1 clean + EDA<br/>fill values → NaN, gaps ≤ 3 h filled"]
    S1 --> CLEAN[("clean dataset<br/>263,232 hours")]

    CLEAN --> STAT["Statistical detector<br/>robust z-score, k = 3<br/>+ shock jump rule"]
    CLEAN --> IF["Isolation Forest<br/>10 features, unsupervised<br/>200 trees × 5 seeds"]
    STAT -- "same number of hours" --> IF

    STAT --> OR{"either flags<br/>→ anomalous hour"}
    IF --> OR
    OR --> IV["hours → intervals<br/>join gaps ≤ 2 h, drop &lt; 3 h"]
    IV --> CAT[("anomaly catalogue<br/>2,301 intervals")]

    RC[("Richardson–Cane<br/>ICME catalogue")] --> CLS
    CAT --> CLS["classify<br/>ICME / SIR / HSS / shock<br/>physics rules"]
    CLS --> DST["link with Dst<br/>storm or not, vs chance"]
    DST --> MODEL["Dst physics model<br/>O'Brien & McPherron 2000<br/>why storms happen"]

    RC -. validation .-> VAL["recall, chance level,<br/>unseen years"]
    DONKI[("NASA DONKI<br/>shocks, streams")] -. validation .-> VAL
    STAT -.-> VAL
    IF -.-> VAL

    CAT --> APP["Streamlit app<br/>+ website"]
    NOAA[("NOAA real-time<br/>solar wind")] --> LIVE["step10 live<br/>both detectors + Dst model"]
    LIVE --> APP
```

## Data

NASA OMNIWeb [data form](https://omniweb.gsfc.nasa.gov/form/dx1.html): "Create file", "Hourly averaged", 1996-01-01 to the latest hour available (2026-01-10 at download time).
Variables: IMF magnitude, By/Bz GSM, RMS field vector, proton temperature, density, speed, alpha/proton ratio, flow pressure, plasma beta, Kp, sunspot number, Dst, AE, proton flux >10 MeV.

`python step0_download.py` sends this request and saves `data/raw/omni2_hourly.lst` (not committed). The cleaned dataset is `data/processed/omni_hourly_clean.csv`. The ICME catalogue starts in May 1996, hence the start year.

## Run

```bash
pip install -r requirements.txt
python step0_download.py             # raw data from NASA OMNIWeb
python step1_clean_eda.py            # clean data + EDA plots
python step2_stat_detection.py       # statistical detector, all baselines x thresholds
python step3_validate.py             # score every config against ICMEs and Dst storms
python step4_ml_detection.py         # Isolation Forest vs statistical, on unseen years in both directions
python step4b_other_algorithms.py    # Isolation Forest vs MCD, LOF, DBSCAN
python step5_final_detectors.py      # final detectors on all years, threshold choice, link with Dst
python step6_catalogue.py            # catalogue, classification, storms by type
python step7_case_studies.py         # plots of four events
python step8_dst_model.py            # physics model: why do some anomalies cause storms?
python step9_nasa_donki.py           # comparison with NASA's DONKI event database
python step10_live.py                # is the solar wind unusual right now? (NOAA real-time data)
python export_site_data.py           # data for the website
python -m http.server 8601 --directory site    # website at http://localhost:8601, see site/README.md
```

## Layout

```
src/load_omni.py        read the .lst file, OMNI fill values -> NaN
src/preprocess.py       impossible-value checks, <= 3 h gap interpolation
src/eda.py              all plots
src/stat_detector.py    robust z-score / IQR fences, shock jump rule, flagged hours -> intervals
src/ml_detector.py      features and Isolation Forest
src/validate.py         reference event lists, event-level scores
src/geomagnetic.py      min Dst per interval, comparison with chance
src/classify.py         ICME / SIR / HSS / shock rules
src/dst_model.py        Dst from the solar wind (O'Brien & McPherron 2000)

data/catalogs/richardson_cane_icme.xlsx      ICME list (doi:10.7910/DVN/C2MHTH)
data/catalogs/storm_drivers_1996_2026.txt    storms and their drivers, CC-BY 4.0 (Pedersen et al., doi:10.5281/zenodo.22142430)
data/catalogs/nasa_donki.csv                 shocks and fast streams at Earth from NASA DONKI (downloaded by step 9)

results/anomaly_catalogue.csv        MAIN RESULT: one row per anomalous interval
results/storms_by_type.csv           storm share per type, against chance
results/classification_check.csv     rules tested on events of known type
results/shock_like_events.csv        shock-like jumps
results/threshold_sensitivity.csv    k = 2.0 to 4.0 for each detector, either, both
results/dst_link_without_bz.csv      link with storms when Bz is not used
results/detector_comparison.csv      statistical vs Isolation Forest, built on one block of years, scored on both
results/unmatched_events.csv         what the events are that match neither an ICME nor a storm
results/algorithm_comparison.csv     Isolation Forest vs MCD, LOF, DBSCAN
results/stat_summary.csv, stat_validation.csv, stat_intervals/    every statistical config
results/flagged_hours.csv            hours flagged by the final detectors
results/storms_dst_below_50.csv      storm list built from Dst
results/why_storms.csv               intervals with and without a storm, per type
results/donki_*.csv, icme_candidates_vs_nasa.csv    comparison with NASA DONKI
results/figures/                     plots
```

Each `src` file with real logic has a self-check, e.g. `python -m src.classify`.

## Decisions so far

| Decision | Reason |
|---|---|
| Keep extreme values, remove only impossible ones (none found) | Extremes are the events we want to detect |
| Interpolate gaps ≤ 3 h, flag every filled hour | Fill telemetry gaps without inventing structure |
| Drop proton flux >10 MeV | Empty from mid-2020 onwards, patchy before 2006 |
| log10 for Np, Tp, \|B\| | Skew 3.3 / 8.0 / 2.9 → about 0 (≤ 0.2) after log |
| Robust z (median/MAD), not mean/std | Big storms inflate mean/std and hide themselves |
| Shock = V, Np and B all jump up in the same hour | "Any one jumps" flagged 12–16 % of all hours |
| Compare global vs 27-day rolling baseline | Normal \|B\| is ~4 nT at solar min, ~7 nT at solar max |
| Validate against two lists: R&C ICMEs (shock -> ICME end) and Dst < -50 storms | No single list covers every anomaly type |
| A detection up to 12 h before a storm counts as catching it | Dst responds hours after the solar wind driver |
| Dst of an interval is read until 12 h after it ends, or until the next interval starts | Otherwise the storm of the next interval is counted twice (7 September 2017: -148 instead of -28 nT) |
| Compare every score with chance level: the average of 1000 random time shifts of the same detections (`icme_recall_by_chance`). Shifts of at most a year, which stay in the same part of the solar cycle, give 35 % instead of 32 % | Many or long detections overlap events by accident |
| Global baseline beat the 27-day rolling one (k = 3.5: 98 % of intense storms vs 93 %, 61 % of ICMEs vs 55 %, with fewer hours flagged) | Around big storms the rolling baseline rises with the activity and hides the storm |
| IQR fence 2.0 ≈ MAD z 3.5 (64 % vs 61 % ICME recall at 4.2 % vs 3.9 % of hours) | After log10 the data is nearly symmetric, so IQR ≈ 1.35 σ: the two are almost the same test |
| ML detector: Isolation Forest, unsupervised | No complete labels exist (the ICME list covers only one event type), and training on the list we validate with would be circular |
| Dst and V·Bz are not ML features | They would build the storm result into the detector |
| ML flags the same number of hours as the statistical detector | Otherwise the method that flags more hours wins automatically |
| Isolation Forest rather than LOF or MCD | Same hours flagged: 72 % ICME recall vs 61 % (LOF) and 37 % (MCD). In LOF the hours of one long ICME are each other's neighbours and look normal |
| Isolation Forest rather than DBSCAN | DBSCAN scores about the same (74 %), but gives no anomaly score, cannot label new data, and a 20 % change of eps moves the flagged hours between 3.7 % and 15 % |
| Extra check on unseen years (the final detectors use all of 1996–2026; separate versions were built on one block of years and applied to the other) | Combined detector: 80 % of ICMEs when built on 1996–2014 and tested on 2015–2026, 81 % the other way round, so the method carries over |
| Final detectors are built on all of 1996–2026 | Unsupervised: they never see ICME labels or Dst, so using all years leaks nothing |
| **Final detector: an hour is anomalous if either detector flags it, k = 3.0** | Missing an event is worse than a false alarm. Going lower (k = 2.5) finds 92 % of ICMEs but flags 19 % of hours and chance alone gives 50 %. k = 3.5 is more precise (58 % vs 43 % of events explained) but misses 80 more storms |
| Confidence: high = both detectors flag the same hour at least once, candidate = they never do; `detected_by` names the detector(s) | Keeps the extra detections without hiding that they are weaker: 35 % of high vs 15 % of candidate intervals contain a storm |
| Live panel uses the existing detector and Dst model, no new forecasting model | Nothing new to validate; the browser code gives the same flags as Python on all 26,304 hours of 2023–2025, and the same Dst |
| Classification by physics rules, not ML | Complete labels exist for ICMEs only; rules can be explained and come from published criteria |
| Rules tested with the ICME catalogue hidden | Of known HSS/SIR intervals, 79 % are labelled HSS or SIR and 0.7 % ICME candidate. Of known ICMEs only 35 % are recognised, so the ICME label mainly relies on the catalogue |

## Classification rules (first match wins)

| Type | Rule | Source |
|---|---|---|
| ICME | Overlaps the Richardson & Cane catalogue | Richardson & Cane |
| ICME candidate | At least 6 h with Tp below half of the expected value for that speed, plus one of: beta < 0.5, alpha/proton > 0.08, strong and smooth \|B\| (> 8 nT, RMS/\|B\| < 0.3) | Richardson & Cane 1995; Zurbuchen & Richardson 2006; the beta and \|B\| limits are our choice |
| SIR | Speed rises by ≥ 100 km/s, density peaks before speed, plasma is heated, total pressure piles up | Jian et al. 2006 (signatures); the numbers are our choice |
| HSS | Median speed ≥ 500 km/s and not cold | Grandin et al. 2019 (500 km/s) |
| Unclassified | Nothing above. Mostly moderate disturbances in slow wind; 29 % are intervals of unusually weak field (max \|B\| < 4 nT), none of which had a storm | |
| Shock tag (separate) | From the hour before to the hour after: V up by > 25 km/s, \|B\| and Np ratio > 1.2, Tp ratio > 0.83 | Fast-forward criteria of the Helsinki IPshocks database |

## Limitations

- **Hourly data smears shocks**, so they are called "shock-like". 54 % of catalogue ICME arrivals have one within 3 h (3 % by chance).
- **The global baseline flags more hours in active years**: 13.9 % of hours in 2003 (median speed 533 km/s) against 0.7 % in 2020 (k = 3.5).
- **The choices of k and baseline were made on the same events used for scoring**; the test on unseen years limits this risk but does not remove it.
- **About a third of the intervals are unclassified.**
- **The SIR rule looks one day around each interval**, so a short disturbance just before a SIR can also get the label (26 September 2017).
- **Data goes missing during intense storms.** Dst comes from ground stations and is never missing, so it can be used to check. Share of raw hours with at least one of V, Np, Tp, \|B\|, Bz missing:

| Dst (nT) | Hours | Missing |
|---|---|---|
| > -30 (quiet) | 229,676 | 2.4 % |
| -30 to -50 | 23,423 | 1.4 % |
| -50 to -100 (storm) | 8,589 | 1.3 % |
| ≤ -100 (intense) | 1,544 | 5.1 % |

Most of the intense-storm gaps are before 2004: from 2004 on the share is 1.2 %. The clearest case is the October 2003 storm, where speed is missing in 59 of 120 hours, so its maximum values in the catalogue are incomplete. The effect on recall is small: of the 138 missed storms only 3 had a gap. Hours with missing values count as "not flagged", although the truth is "unknown".
