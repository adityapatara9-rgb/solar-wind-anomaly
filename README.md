# Solar Wind Anomaly Detection

Finding unusual solar wind intervals in hourly OMNI data (2015–2026) with statistical and machine-learning methods, classifying them (ICME / HSS / SIR / shock) and checking which ones caused geomagnetic storms (Dst).

> _TODO: 2–3 lines in your own words: why this project, what you wanted to find out._

## Status

- [x] Data download, cleaning, exploratory analysis
- [x] Statistical detector (robust z-score + shock jump rule)
- [ ] ML detector
- [ ] Validation against the Richardson–Cane ICME catalogue
- [ ] Classification + Dst comparison
- [ ] Report, Streamlit app

## Data

NASA OMNIWeb [data form](https://omniweb.gsfc.nasa.gov/form/dx1.html): "Create file", "Hourly averaged", 2015-01-01 to the latest hour available (2026-01-10 at download time).
Variables: IMF magnitude, By/Bz GSM, RMS field vector, proton temperature, density, speed, alpha/proton ratio, flow pressure, plasma beta, Kp, sunspot number, Dst, AE, proton flux >10 MeV.

Save the `.lst` file as `data/raw/omni2_hourly.lst` (not committed). The cleaned dataset is `data/processed/omni_hourly_clean.csv`.

## Run

```bash
pip install -r requirements.txt
python step1_clean_eda.py        # clean data + EDA plots
python step2_stat_detection.py   # statistical detector, all baselines x thresholds
```

## Layout

```
step1_clean_eda.py         steps 1-3: load -> clean -> save -> plots
step2_stat_detection.py    step 4: statistical detector
src/load_omni.py           read the .lst file, OMNI fill values -> NaN
src/preprocess.py          impossible-value checks, <= 3 h gap interpolation
src/eda.py                 all plots
src/stat_detector.py       robust z-score, shock jump rule, flagged hours -> intervals
results/figures/           plots
results/stat_intervals/    detected intervals for each baseline / threshold
results/stat_summary.csv   one row per baseline / threshold
```

Each `src` file with real logic has a self-check: `python -m src.preprocess`, `python -m src.stat_detector`.

## Decisions so far

| Decision | Reason |
|---|---|
| Keep extreme values, remove only impossible ones (none found) | Extremes are the events we want to detect |
| Interpolate gaps ≤ 3 h, flag every filled hour | Fill telemetry gaps without inventing structure |
| Drop proton flux >10 MeV | Empty from mid-2020 onwards |
| log10 for Np, Tp, \|B\| | Skew 3.4 / 5.5 / 2.6 → ~0 after log |
| Robust z (median/MAD), not mean/std | Big storms inflate mean/std and hide themselves |
| Shock = V, Np and B all jump up in the same hour | "Any one jumps" flagged 12–16 % of all hours |
| Compare global vs 27-day rolling baseline | Normal \|B\| is ~4 nT at solar min, ~7 nT at solar max |
