#!/usr/bin/env python3
"""Post-processing: structural tests across baselines, party attribution, district entitlements,
Part-9 lists, maps and markdown tables used in REPORT.md. Run after build_model.py."""
import os, sys, json
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_model as bm  # noqa: E402

ROOT = bm.ROOT
OUT = bm.OUT
RAW = bm.RAW
MD = os.path.join(OUT, "report_tables")
os.makedirs(MD, exist_ok=True)
os.makedirs(os.path.join(OUT, "maps"), exist_ok=True)
REF = bm.REF
STATES = bm.STATES


def md(df, name, floatfmt=None):
    path = os.path.join(MD, name + ".md")
    with open(path, "w") as f:
        f.write(df.to_markdown(index=False, floatfmt=floatfmt or ".2f"))
    return path


sc = pd.read_csv(os.path.join(OUT, "allocation_raw.csv"), index_col=0)
pop = REF.loc[sc.index, "pop2011"]

# ---------------------------------------------------------------- 1. allocation tables (Part 3)
cols = ["G_uniform50_ceil", "A_pop2011_850", "B_base_plus_pop", "C_bounded_850"]
rows = []
for s in sc.index:
    r = {"State/UT": s, "Region": REF.loc[s, "region"], "Pop 2011 (m)": round(pop[s] / 1e6, 2),
         "Now": sc.loc[s, "current_543"], "Share now %": round(100 * sc.loc[s, "current_543"] / 543, 2)}
    for c, lab in zip(cols, ["Govt +50%", "A strict", "B base+pop", "C bounded"]):
        r[lab] = sc.loc[s, c]
        r[f"{lab} Δ"] = sc.loc[s, c] - sc.loc[s, "current_543"]
        r[f"{lab} share %"] = round(100 * sc.loc[s, c] / sc[c].sum(), 2)
    r["A (fixed 543)"] = sc.loc[s, "A_pop2011_543"]
    rows.append(r)
T = pd.DataFrame(rows)
tot = {"State/UT": "INDIA", "Region": "", "Pop 2011 (m)": round(pop.sum() / 1e6, 2), "Now": 543, "Share now %": 100}
for lab, c in zip(["Govt +50%", "A strict", "B base+pop", "C bounded"], cols):
    tot[lab] = sc[c].sum(); tot[f"{lab} Δ"] = sc[c].sum() - 543; tot[f"{lab} share %"] = 100
tot["A (fixed 543)"] = 543
T = pd.concat([T, pd.DataFrame([tot])])
T.to_csv(os.path.join(OUT, "allocation_wide_main.csv"), index=False)
md(T[["State/UT", "Pop 2011 (m)", "Now", "Share now %", "Govt +50%", "Govt +50% share %", "A strict", "A strict Δ",
      "A strict share %", "B base+pop", "B base+pop share %", "C bounded", "C bounded share %", "A (fixed 543)"]],
   "t_allocation_main")

# per-scenario detail tables (pop per MP, % increase)
det = pd.read_csv(os.path.join(OUT, "allocation_scenarios_long.csv"))
for c in ["G_uniform50_ceil", "A_pop2011_850", "B_base_plus_pop", "C_bounded_850"]:
    x = det[det.scenario == c][["state", "current_seats", "seats", "change", "pct_change", "pop2011_per_mp",
                                "share_pct", "share_change_pp"]]
    x.columns = ["State/UT", "Now", "Seats", "Δ", "% Δ", "Pop/MP (2011)", "Share %", "Δ share (pp)"]
    md(x, f"t_alloc_{c}")

# region summary
reg = det.groupby(["scenario", "region"]).seats.sum().unstack(0)
reg = reg[["current_543", "G_uniform50_ceil", "A_pop2011_850", "A_pop2011_543", "B_base_plus_pop", "C_bounded_850"]]
regsh = (reg / reg.sum() * 100).round(2)
R = pd.concat([reg.add_suffix(" seats"), regsh.add_suffix(" %")], axis=1).reset_index()
R["pop2011 %"] = R.region.map(REF.groupby("region").pop2011.sum() / REF.pop2011.sum() * 100).round(2)
R.to_csv(os.path.join(OUT, "allocation_by_region.csv"), index=False)
md(R[["region", "pop2011 %", "current_543 %", "G_uniform50_ceil %", "A_pop2011_850 %", "B_base_plus_pop %",
      "C_bounded_850 %", "current_543 seats", "A_pop2011_850 seats"]], "t_region")

# malapportionment index: pop per MP relative to national (2011)
mal = pd.DataFrame({"State/UT": sc.index})
for c in ["current_543", "G_uniform50_ceil", "A_pop2011_850", "B_base_plus_pop", "C_bounded_850"]:
    nat = pop.sum() / sc[c].sum()
    mal[c] = (pop.values / sc[c].values / nat).round(2)
mal.to_csv(os.path.join(OUT, "representation_index_pop_per_mp_vs_national.csv"), index=False)
md(mal[mal["State/UT"].isin(["Uttar Pradesh", "Bihar", "Rajasthan", "Madhya Pradesh", "Maharashtra", "Gujarat",
                             "West Bengal", "Tamil Nadu", "Kerala", "Karnataka", "Andhra Pradesh", "Telangana",
                             "Punjab", "Odisha", "Delhi", "Haryana", "Himachal Pradesh"])], "t_malapportionment")

# ---------------------------------------------------------------- 2. structural test across baselines (Part 7)
ss24 = pd.read_csv(os.path.join(OUT, "seatshare_2024_by_state.csv"), index_col=0).reindex(STATES).fillna(0)
ss14 = pd.read_csv(os.path.join(OUT, "seatshare_2014_by_state.csv"), index_col=0).reindex(STATES).fillna(0)
s19 = pd.read_csv(os.path.join(ROOT, "data", "ls2019_nda_seats_secondary.csv"), index_col=0).reindex(STATES)
ss19 = (s19.NDA_2019 / s19.seats)
bjp19 = (s19.BJP_2019 / s19.seats)
rows = []
for c in sc.columns:
    n = sc[c]
    rows.append({"scenario": c, "house": n.sum(),
                 "NDA% (2014 state seat shares)": round(100 * (n * ss14.NDA).sum() / n.sum(), 2),
                 "NDA% (2019, secondary)": round(100 * (n * ss19).sum() / n.sum(), 2),
                 "BJP% (2019, secondary)": round(100 * (n * bjp19).sum() / n.sum(), 2),
                 "NDA% (2024 state seat shares)": round(100 * (n * ss24.NDA).sum() / n.sum(), 2),
                 "INDIA% (2024)": round(100 * (n * ss24.INDIA).sum() / n.sum(), 2),
                 "NDA seats @2024 shares": round((n * ss24.NDA).sum(), 1),
                 "NDA seats @2019 shares": round((n * ss19).sum(), 1),
                 "NDA seats @2014 shares": round((n * ss14.NDA).sum(), 1)})
ST = pd.DataFrame(rows)
ST.to_csv(os.path.join(OUT, "structural_test_by_baseline.csv"), index=False)
md(ST, "t_structural")

# ---------------------------------------------------------------- 3. simulation tables (Part 8)
sim = pd.read_csv(os.path.join(OUT, "simulation_summary.csv"))
sim["cell"] = sim.NDA.astype(str) + " / " + sim.INDIA.astype(str) + " / " + sim.OTH.astype(str)
order = ["actual_2024_PCs", "current_543", "G_uniform50_floor", "G_uniform50_ceil", "P_prorata_850",
         "A_pop2011_543", "A_pop2011_850", "A_noloss_850", "B_base_plus_pop", "C_bounded_850"]
P = sim.pivot(index="scenario", columns="simulation", values="cell").reindex(order).fillna("–").reset_index()
P.insert(1, "house", P.scenario.map(sim.groupby("scenario").seats.first()))
P.to_csv(os.path.join(OUT, "simulation_matrix.csv"), index=False)
md(P, "t_sim_matrix")
sh = sim[sim.simulation.str.startswith(("S1", "S2", "S3"))].copy()
sh["NDA %"] = (100 * sh.NDA / sh.seats).round(2)
sh["maj"] = sh.seats // 2 + 1
sh["NDA majority?"] = np.where(sh.NDA >= sh.maj, "yes", "no")
md(sh[["scenario", "simulation", "seats", "NDA", "INDIA", "OTH", "NDA %", "NDA majority?"]], "t_sim_long")

bys = pd.read_csv(os.path.join(OUT, "simulation_by_state.csv"))
b1 = bys[bys.simulation == "S1_no_change"].pivot_table(index="state", columns="scenario", values=["NDA", "INDIA", "OTH", "seats"])
flat = pd.DataFrame(index=STATES)
for c in ["actual_2024_PCs", "current_543", "G_uniform50_ceil", "A_pop2011_850", "B_base_plus_pop", "C_bounded_850"]:
    flat[c] = (b1[("NDA", c)].reindex(STATES).fillna(0).astype(int).astype(str) + "/" +
               b1[("INDIA", c)].reindex(STATES).fillna(0).astype(int).astype(str) + "/" +
               b1[("OTH", c)].reindex(STATES).fillna(0).astype(int).astype(str))
flat = flat.reset_index().rename(columns={"index": "State/UT"})
flat.to_csv(os.path.join(OUT, "sim1_state_NDA_INDIA_OTH.csv"), index=False)
md(flat, "t_sim1_states")

# ---------------------------------------------------------------- 4. party attribution (S1)
d24 = bm.load_2024()
d24 = d24[d24.party != "None of the Above"]
best = d24.sort_values("tv", ascending=False).groupby(["state", "pc_no", "front"]).party.first()
U = pd.read_csv(os.path.join(OUT, "building_blocks_assembly_segments.csv"))
Ui = U.set_index("uid")
party_rows = []
for c in ["current_543", "G_uniform50_ceil", "A_pop2011_850", "B_base_plus_pop", "C_bounded_850"]:
    db = pd.read_csv(os.path.join(OUT, f"constituencies_{c}.csv"))
    pcs = pd.read_csv(os.path.join(OUT, f"pieces_{c}.csv")) if os.path.exists(os.path.join(OUT, f"pieces_{c}.csv")) else None
    if pcs is None:
        continue
    pcs["pc_no"] = pcs.uid.map(Ui.pc_no)
    pcs["w"] = pcs.frac * pcs.uid.map(Ui.weight)
    par = pcs.groupby(["state", "seq", "pc_no"]).w.sum().reset_index().sort_values("w", ascending=False)
    attrib = []
    for r in db.itertuples():
        cand = par[(par.state == r.state) & (par.seq == r.seq)]
        p = None
        for pc in cand.pc_no:
            key = (r.state, int(pc), r.winner_front)
            if key in best.index:
                p = best.loc[key]
                break
        if p is None:
            p = r.winner_front.split(":", 1)[-1] if r.winner_front.startswith("OTH") else (
                "Independent" if r.winner_front.startswith("IND") else r.winner_front)
        attrib.append(p)
    db["winner_party_attributed"] = attrib
    db.to_csv(os.path.join(OUT, f"constituencies_{c}.csv"), index=False)
    vc = db.winner_party_attributed.value_counts()
    for p, v in vc.items():
        party_rows.append({"scenario": c, "party": p, "seats": v})
PR = pd.DataFrame(party_rows)
act = d24.sort_values("tv", ascending=False).groupby(["state", "pc_no"]).party.first().value_counts()
for p, v in act.items():
    PR = pd.concat([PR, pd.DataFrame([{"scenario": "actual_2024", "party": p, "seats": v}])])
PW = PR.pivot_table(index="party", columns="scenario", values="seats", fill_value=0)
PW = PW[["actual_2024", "current_543", "G_uniform50_ceil", "A_pop2011_850", "B_base_plus_pop", "C_bounded_850"]]
PW = PW.sort_values("actual_2024", ascending=False)
PW.to_csv(os.path.join(OUT, "sim1_party_attribution.csv"))
md(PW.head(25).reset_index(), "t_party", floatfmt=".0f")

# ---------------------------------------------------------------- 5. districts & Part-9 lists
import geopandas as gpd  # noqa: E402
ac = gpd.read_file(os.path.join(RAW, "maps/assembly-constituencies/India_AC.shp"))
ac["state"] = ac.ST_NAME.map(bm.norm_state)
ac["acn"] = ac.AC_NO.astype(int)
ap = ac.state == "Andhra Pradesh"
ac.loc[ap & (ac.acn <= 119), "state"] = "Telangana"
ac.loc[ap & (ac.acn > 119), "acn"] -= 119
ac = ac[~ac.state.isin(bm.PC_LEVEL_STATES)]
ac = ac.drop_duplicates(["state", "acn"])
ac["uid"] = ac.state + "|AC" + ac.acn.astype(str)
U["district"] = U.uid.map(ac.set_index("uid").DIST_NAME.str.title())
U.to_csv(os.path.join(OUT, "building_blocks_assembly_segments.csv"), index=False)

dist = U.dropna(subset=["district"]).groupby(["state", "district"]).weight.sum().reset_index()
stw = U.groupby("state").weight.sum()
for c in ["current_543", "G_uniform50_ceil", "A_pop2011_850"]:
    dist[c] = (dist.weight / dist.state.map(stw) * dist.state.map(sc[c])).round(2)
dist["gain_G"] = (dist.G_uniform50_ceil - dist.current_543).round(2)
dist["gain_A"] = (dist.A_pop2011_850 - dist.current_543).round(2)
dist = dist.rename(columns={"weight": "electors_2014"})
dist.sort_values("gain_A", ascending=False).to_csv(os.path.join(OUT, "district_seat_entitlements.csv"), index=False)
md(dist.sort_values("gain_A", ascending=False).head(30)[["state", "district", "electors_2014", "current_543",
                                                          "G_uniform50_ceil", "A_pop2011_850", "gain_A"]],
   "t_districts_top")

# PC split entitlement under G and A
pcw = U.groupby(["state", "pc_no"]).agg(electors=("weight", "sum"), pc_name=("pc_name", "first"),
                                        pc_type=("pc_type", "first")).reset_index()
w24 = bm.winners(bm.pc_front_table(bm.load_2024()))
pcw = pcw.merge(w24[["state", "pc_no", "winner", "margin_pct"]], on=["state", "pc_no"], how="left")
pn = d24.groupby(["state", "pc_no"]).pc_name.first()
pcw["pc_name"] = [pn.get((s, n), x) for s, n, x in zip(pcw.state, pcw.pc_no, pcw.pc_name)]
for c in ["G_uniform50_ceil", "A_pop2011_850"]:
    pcw[f"entitlement_{c}"] = (pcw.electors / pcw.state.map(stw) * pcw.state.map(sc[c])).round(2)
pcw["entitlement_now"] = (pcw.electors / pcw.state.map(stw) * pcw.state.map(sc["current_543"])).round(2)
pcw.sort_values("entitlement_A_pop2011_850", ascending=False).to_csv(os.path.join(OUT, "pc_split_entitlements.csv"),
                                                                     index=False)
md(pcw.sort_values("entitlement_A_pop2011_850", ascending=False).head(30)[
    ["state", "pc_name", "electors", "winner", "margin_pct", "entitlement_now", "entitlement_G_uniform50_ceil",
     "entitlement_A_pop2011_850"]], "t_pc_split_top")

# flips & reserved changes in G and A
for c in ["G_uniform50_ceil", "A_pop2011_850"]:
    db = pd.read_csv(os.path.join(OUT, f"constituencies_{c}.csv"))
    fl = db[db.flips_vs_majority_parent].sort_values("margin_pct")
    fl[["new_pc_id", "state", "parent_pcs", "majority_parent_2024_winner", "winner_front", "winner_party_attributed",
        "nda_pct", "india_pct", "margin_pct", "reserved"]].to_csv(os.path.join(OUT, f"flips_{c}.csv"), index=False)
    mx = db[db.parent_winners_differ].sort_values("margin_pct")
    mx[["new_pc_id", "state", "parent_pcs", "winner_front", "nda_pct", "india_pct", "margin_pct"]].to_csv(
        os.path.join(OUT, f"mixed_parentage_{c}.csv"), index=False)
    summ = db.groupby("state").agg(new_seats=("seq", "size"), multi_parent=("parent_count", lambda x: (x > 1).sum()),
                                   mixed_parent_winners=("parent_winners_differ", "sum"),
                                   flips=("flips_vs_majority_parent", "sum"),
                                   SC=("reserved", lambda x: (x == "SC").sum()),
                                   ST=("reserved", lambda x: (x == "ST").sum()),
                                   median_margin=("margin_pct", "median"),
                                   NDA=("winner_bloc", lambda x: (x == "NDA").sum()),
                                   INDIA=("winner_bloc", lambda x: (x == "INDIA").sum()),
                                   OTH=("winner_bloc", lambda x: (x == "OTH").sum())).reset_index()
    summ.insert(1, "current", summ.state.map(sc["current_543"]))
    summ.to_csv(os.path.join(OUT, f"restructuring_summary_{c}.csv"), index=False)
    md(summ, f"t_restructuring_{c}", floatfmt=".1f")
    md(fl.head(40)[["state", "parent_pcs", "majority_parent_2024_winner", "winner_front", "nda_pct", "india_pct",
                    "margin_pct"]], f"t_flips_{c}")

# reserved
res = pd.read_csv(os.path.join(OUT, "reserved_seats_by_state.csv"))
md(res[["state", "sc_pct_2011", "st_pct_2011", "current_SC_seats_2008", "current_ST_seats_2008",
        "current_543_SC_2011basis", "current_543_ST_2011basis", "G_uniform50_ceil_SC_2011basis",
        "G_uniform50_ceil_ST_2011basis", "A_pop2011_850_SC_2011basis", "A_pop2011_850_ST_2011basis"]], "t_reserved",
   floatfmt=".2f")

# historical
hist = pd.read_csv(os.path.join(OUT, "historical_state_results_2014_2024.csv"), index_col=0)
hist["NDA_2019_secondary"] = s19.NDA_2019
hist["BJP_2019_secondary"] = s19.BJP_2019
# 2004 / 2009 BJP & INC seats from DataMeet parliament.csv (pre-2014 boundaries: 2004 = 1976 delimitation)
pc = pd.read_csv(os.path.join(RAW, "india-election-data/parliament-elections/parliament.csv"), low_memory=False)
for yr in (2004, 2009):
    x = pc[pc.YEAR == yr].copy()
    x["VOTES"] = pd.to_numeric(x.VOTES, errors="coerce")
    w = x.sort_values("VOTES", ascending=False).groupby(["STATE", "PC"]).head(1)
    for p in ("BJP", "INC"):
        hist.loc["__nat__", f"{p}_seats_{yr}"] = int((w.PARTY == p).sum())
        hist.loc["__nat__", f"{p}_votepct_{yr}"] = round(100 * x[x.PARTY == p].VOTES.sum() / x.VOTES.sum(), 2)
hist.to_csv(os.path.join(OUT, "historical_state_results_2014_2024.csv"))
nat_hist = hist.loc[["__nat__"], [c for c in hist.columns if c.endswith(("2004", "2009"))]]
nat_hist.to_csv(os.path.join(OUT, "historical_national_2004_2009.csv"))
hh = hist.drop(index="__nat__").reset_index().rename(columns={"index": "State/UT"})
md(hh[["State/UT", "seats_2024", "NDA_seats_2014", "NDA_votepct_2014", "NDA_2019_secondary", "NDA_seats_2024",
       "NDA_votepct_2024", "INDIA_seats_2024", "INDIA_votepct_2024", "BJP_votepct_2014", "BJP_votepct_2024",
       "INC_votepct_2014", "INC_votepct_2024"]], "t_history", floatfmt=".1f")

# ---------------------------------------------------------------- 6. maps
import matplotlib  # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

COL = {"NDA": "#E8873A", "INDIA": "#2F6DB5", "OTH": "#8C8C8C"}
pcs_geo = gpd.read_file(os.path.join(RAW, "maps/parliamentary-constituencies/india_pc_2019_simplified.geojson"))
pcs_geo["state"] = pcs_geo.st_name.map(lambda s: bm.norm_state(s) if isinstance(s, str) else None)
pcs_geo["geometry"] = pcs_geo.geometry.buffer(0)
ac["geometry"] = ac.geometry.buffer(0)
old_pc = ac.dissolve(by=["state", "PC_NO"]).reset_index()


def new_geo(c):
    pcs = pd.read_csv(os.path.join(OUT, f"pieces_{c}.csv"))
    a = pcs.sort_values("frac", ascending=False).drop_duplicates("uid")
    g = ac.merge(a[["uid", "seq"]], on="uid", how="inner")
    g = g.dissolve(by=["state", "seq"]).reset_index()
    db = pd.read_csv(os.path.join(OUT, f"constituencies_{c}.csv"))
    return g.merge(db[["state", "seq", "winner_bloc", "margin_pct", "reserved"]], on=["state", "seq"], how="left")


geos = {c: new_geo(c) for c in ["current_543", "G_uniform50_ceil", "A_pop2011_850"]}
pc_actual = pcs_geo.copy()
w24b = w24.assign(bloc=w24.winner.map(bm.bloc))
pc_actual = pc_actual.merge(w24b[["state", "pc_no", "bloc"]], on=["state", "pc_no"], how="left")

fig, axs = plt.subplots(1, 3, figsize=(24, 9.5))
for ax, (title, g, colname) in zip(axs, [("Actual 2024 result, 543 PCs", pc_actual, "bloc"),
                                         ("Illustrative +50% map (824), 2024 votes", geos["G_uniform50_ceil"], "winner_bloc"),
                                         ("Illustrative strict-population map (850), 2024 votes", geos["A_pop2011_850"], "winner_bloc")]):
    g.plot(ax=ax, color=g[colname].map(COL).fillna("#EEEEEE"), edgecolor="white", linewidth=0.15)
    ax.set_title(title, fontsize=13)
    ax.set_axis_off()
axs[0].legend(handles=[Patch(color=v, label=k) for k, v in COL.items()], loc="lower left")
fig.suptitle("Illustrative only - not official boundaries. New constituencies = contiguous runs of 2008 assembly segments "
             "(Assam, J&K, Ladakh not drawn: 2022-23 boundaries).", fontsize=10)
plt.tight_layout()
plt.savefig(os.path.join(OUT, "maps", "national_actual_vs_G_vs_A.png"), dpi=110)
plt.close()

# state choropleth of share change
st_geo = pcs_geo.dissolve(by="state").reset_index()
st_geo["dA"] = st_geo.state.map(100 * sc.A_pop2011_850 / 850 - 100 * sc.current_543 / 543)
fig, ax = plt.subplots(figsize=(9, 10))
st_geo.plot(column="dA", cmap="RdBu", vmin=-1.5, vmax=1.5, legend=True, ax=ax, edgecolor="black", linewidth=0.3,
            legend_kwds={"label": "change in share of Lok Sabha seats, pp (Scenario A vs today)", "shrink": 0.6})
for r in st_geo.itertuples():
    if abs(r.dA) >= 0.25:
        p = r.geometry.representative_point()
        ax.annotate(f"{r.dA:+.1f}", (p.x, p.y), ha="center", fontsize=8)
ax.set_axis_off()
ax.set_title("Strict population allocation (Census 2011, 850): who gains/loses national weight")
plt.savefig(os.path.join(OUT, "maps", "state_share_change_scenarioA.png"), dpi=110, bbox_inches="tight")
plt.close()

# per-state panels: old PCs vs G vs A
for s in sorted(set(geos["G_uniform50_ceil"].state)):
    n_now = int(sc.loc[s, "current_543"])
    if n_now < 3:
        continue
    fig, axs = plt.subplots(1, 3, figsize=(18, 6.5))
    o = pc_actual[pc_actual.state == s]
    o.plot(ax=axs[0], color=o.bloc.map(COL).fillna("#EEE"), edgecolor="black", linewidth=0.4)
    axs[0].set_title(f"{s}: 2024 actual ({n_now} PCs)")
    for ax, c, lab in [(axs[1], "G_uniform50_ceil", "+50% (Govt design)"), (axs[2], "A_pop2011_850", "Strict population")]:
        g = geos[c][geos[c].state == s]
        g.plot(ax=ax, color=g.winner_bloc.map(COL).fillna("#EEE"), edgecolor="white", linewidth=0.6)
        old_pc[old_pc.state == s].boundary.plot(ax=ax, color="black", linewidth=0.35)
        ax.set_title(f"{lab}: {int(sc.loc[s, c])} seats (black = 2008 PC lines)")
    for ax in axs:
        ax.set_axis_off()
    axs[0].legend(handles=[Patch(color=v, label=k) for k, v in COL.items()], loc="lower left", fontsize=8)
    fig.suptitle("ILLUSTRATIVE geography, 2024 votes reconstructed by assembly segment - not an official map", fontsize=9)
    plt.tight_layout()
    plt.savefig(os.path.join(OUT, "maps", f"state_{s.replace(' ', '_').replace('&', 'and')}.png"), dpi=90)
    plt.close()

# contiguity diagnostics
diag = []
for c, g in geos.items():
    parts = g.geometry.apply(lambda x: len(getattr(x, "geoms", [x])))
    diag.append({"scenario": c, "constituencies_mapped": len(g), "multi_part_polygons": int((parts > 1).sum())})
pd.DataFrame(diag).to_csv(os.path.join(OUT, "map_contiguity_diagnostics.csv"), index=False)
print(pd.DataFrame(diag))
print("done")
