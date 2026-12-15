"""Step 0: download the hourly OMNI2 data from NASA OMNIWeb.

    python step0_download.py
"""
import re
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

import pandas as pd

URL = "https://omniweb.gsfc.nasa.gov/cgi/nx1.cgi"
START, END = "19960101", "20260110"      # END = last day available when the project was done; a later date changes the results
# OMNIWeb variable numbers, in the column order of src/load_omni.py:
# |B|, By, Bz (GSM), RMS of field vector, Tp, Np, V, alpha ratio, pressure, beta, Kp, sunspot no., Dst, AE, proton flux
VARIABLES = [8, 15, 16, 18, 22, 23, 24, 27, 28, 36, 38, 39, 40, 41, 45]
OUT = Path("data/raw/omni2_hourly.lst")


def download():
    form = {"activity": "ftp", "res": "hour", "spacecraft": "omni2", "start_date": START, "end_date": END, "vars": VARIABLES}
    page = urlopen(URL, urlencode(form, doseq=True).encode(), timeout=120).read().decode()
    link = re.search(r'https://[^"]+\.lst', page)
    if link is None:
        raise RuntimeError(f"OMNIWeb returned no data file:\n{page[:500]}")
    data = urlopen(link.group(), timeout=300).read()
    expected = len(pd.date_range(START, END)) * 24
    if len(data.splitlines()) != expected:      # never replace a good file with a broken download
        raise RuntimeError(f"expected {expected} hours, got {len(data.splitlines())}")
    return data


if __name__ == "__main__":
    OUT.write_bytes(download())
    print(f"saved {OUT}")
