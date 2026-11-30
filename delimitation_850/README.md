# 850-seat Lok Sabha delimitation model

Reproducible model of India's delimitation scenarios (state allocation → illustrative constituency map →
2024-baseline simulations). **Read `REPORT.md`.** All boundaries are illustrative, not official.

## Layout
- `REPORT.md`: full report (generated from `REPORT_TEMPLATE.md` + `outputs/report_tables/`)
- `data/state_reference.csv`: Census 2001/2011 population, SC/ST %, urban %, literacy (2011), NFHS-5 TFR. Transcribed; totals reconcile to the official national figures.
- `data/ls2019_nda_seats_secondary.csv`: 2019 state NDA/BJP seats (secondary transcription; BJP = 303)
- `scripts/build_model.py`: allocations, building blocks, constituency cutter, simulations
- `scripts/analyze.py`: structural tests, party attribution, districts, Part-9 lists, maps
- `scripts/render_report.py`: fills tables into the report
- `outputs/`: every CSV, `delimitation_850_model.xlsx` (key sheets), `maps/*.png`

## Reproduce
```
pip install pandas numpy geopandas matplotlib py7zr tabulate openpyxl
mkdir -p /home/user/data && cd /home/user/data
git clone --depth 1 https://github.com/datameet/india-election-data
git clone --depth 1 https://github.com/arjunswaj/elections
git clone --depth 1 https://github.com/answerquest/india-elections2024-results-timewise
git clone --depth 1 --filter=blob:none --sparse https://github.com/datameet/maps && (cd maps && git sparse-checkout set parliamentary-constituencies assembly-constituencies)
python3 -c "import py7zr;py7zr.SevenZipFile('india-elections2024-results-timewise/Elections2024_candidates_votes_changes.csv.7z').extractall('ie24x')"
python3 - <<'PY'
import pandas as pd
d=pd.read_csv('ie24x/Elections2024_candidates_votes_changes.csv',low_memory=False)
d=d.sort_values('timestamp').groupby(['st_name','pc_no','candidate_name','party'],as_index=False).last()
d['tv']=pd.to_numeric(d.total_votes,errors='coerce'); d.to_csv('ie24_final.csv',index=False)
PY
mkdir -p booth && for s in uttar-pradesh gujarat; do tar xzf india-election-data/parliament-elections/election2014/booth-wise-results/$s.csv.tgz -C booth; done
cd <repo>/delimitation_850 && RAW=/home/user/data python3 scripts/build_model.py && python3 scripts/analyze.py && python3 scripts/render_report.py
```
## Plugging in missing data
- 2026/2027 population: add a `pop2026` column to `state_reference.csv` and pass it to `alloc()` in `scenarios()`.
- 2024 Form-20 segment results: replace the uniform-within-PC split in `build_units()` with segment vectors.
- GSDP (Telangana CM's 50:50 population/GSDP formula): `alloc(gsdp, 153) + alloc(pop, 154)` on top of the 543 base.
