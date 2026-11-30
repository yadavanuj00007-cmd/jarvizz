#!/usr/bin/env python3
"""
India 850-seat Lok Sabha delimitation model.

Builds (1) state-wise seat allocations under several scenarios, (2) an ILLUSTRATIVE
constituency geography for each scenario made of whole/partial 2008-delimitation
assembly segments, (3) 2024-baseline electoral simulations on that geography, and
(4) historical comparisons. Every number produced here is a model output, not an
official delimitation. See REPORT.md for methodology and limitations.

Inputs (public, cloned from GitHub; see README for provenance):
  RAW/ie24_final.csv                      final ECI 2024 candidate results (answerquest scrape of results.eci.gov.in)
  RAW/india-election-data/...             DataMeet: 2014 ECI candidate results, 2014 AC electoral rolls,
                                          2014 booth-wise results (UP, Gujarat), 1951-2009 PC results
  RAW/maps/...                            DataMeet: assembly-constituency & PC shapefiles
  data/state_reference.csv                Census 2001/2011 + NFHS-5 TFR (transcribed; see README)
"""
import math, os, re, sys, json
from collections import defaultdict
import numpy as np
import pandas as pd

RAW = os.environ.get("RAW", "/home/user/data")
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "outputs")
os.makedirs(OUT, exist_ok=True)

# ----------------------------------------------------------------------------
# 0. Name normalisation
# ----------------------------------------------------------------------------
ALIAS = {
    "ANDAMANNICOBAR": "Andaman & Nicobar Islands", "ANDAMANNICOBARISLANDS": "Andaman & Nicobar Islands",
    "ANDHRAPRADESH": "Andhra Pradesh", "ARUNACHALPRADESH": "Arunachal Pradesh", "ASSAM": "Assam",
    "BIHAR": "Bihar", "CHANDIGARH": "Chandigarh", "CHHATTISGARH": "Chhattisgarh", "CHATTISGARH": "Chhattisgarh",
    "DADRANAGARHAVELIDAMANDIU": "Dadra & Nagar Haveli and Daman & Diu",
    "DADRANAGARHAVELI": "Dadra & Nagar Haveli and Daman & Diu", "DAMANDIU": "Dadra & Nagar Haveli and Daman & Diu",
    "DELHI": "Delhi", "NCTOFDELHI": "Delhi", "NCTDELHI": "Delhi", "GOA": "Goa", "GUJARAT": "Gujarat",
    "HARYANA": "Haryana", "HIMACHALPRADESH": "Himachal Pradesh", "JAMMUKASHMIR": "Jammu & Kashmir",
    "JHARKHAND": "Jharkhand", "KARNATAKA": "Karnataka", "KERALA": "Kerala", "LADAKH": "Ladakh",
    "LAKSHADWEEP": "Lakshadweep", "MADHYAPRADESH": "Madhya Pradesh", "MAHARASHTRA": "Maharashtra",
    "MANIPUR": "Manipur", "MEGHALAYA": "Meghalaya", "MIZORAM": "Mizoram", "NAGALAND": "Nagaland",
    "ODISHA": "Odisha", "ORISSA": "Odisha", "PUDUCHERRY": "Puducherry", "PUNJAB": "Punjab",
    "RAJASTHAN": "Rajasthan", "SIKKIM": "Sikkim", "TAMILNADU": "Tamil Nadu", "TELANGANA": "Telangana",
    "TRIPURA": "Tripura", "UTTARPRADESH": "Uttar Pradesh", "UTTARAKHAND": "Uttarakhand",
    "UTTARKHAND": "Uttarakhand", "WESTBENGAL": "West Bengal",
}


def norm_state(s):
    k = re.sub(r"[^A-Z]", "", str(s).upper().replace("&", "").replace(" AND ", ""))
    k = k.replace("AND", "") if k not in ALIAS else k
    if k in ALIAS:
        return ALIAS[k]
    raise KeyError(s)


REF = pd.read_csv(os.path.join(ROOT, "data", "state_reference.csv")).set_index("state")
STATES = list(REF.index)
UTS = ["Delhi", "Jammu & Kashmir", "Ladakh", "Chandigarh", "Puducherry", "Andaman & Nicobar Islands",
       "Lakshadweep", "Dadra & Nagar Haveli and Daman & Diu"]

# ----------------------------------------------------------------------------
# 1. Party -> competing front (2024 and 2014)
# ----------------------------------------------------------------------------
NDA24 = {"Bharatiya Janata Party", "Telugu Desam", "Janata Dal  (United)", "Shiv Sena",
         "Lok Janshakti Party(Ram Vilas)", "Janasena Party", "Janata Dal  (Secular)", "Rashtriya Lok Dal",
         "Nationalist Congress Party", "Hindustani Awam Morcha (Secular)", "Asom Gana Parishad",
         "United People’s Party, Liberal", "United People’s Party Liberal", "Apna Dal (Soneylal)", "AJSU Party",
         "Pattali Makkal Katchi", "Amma Makkal Munnettra Kazagam", "Tamil Maanila Congress  (Moopanar)",
         "Rashtriya Lok Morcha", "Suheldev Bharatiya Samaj Party", "Bharath Dharma Jana Sena",
         "Nationalist Democratic Progressive Party", "National People's Party", "Naga Peoples Front",
         "Rashtriya Samaj Paksha", "Sikkim Krantikari Morcha"}
# RPI(Athawale) is an NDA member but fought the BJP in Inner Manipur (friendly fight) -> treated as OTH.
INDIA24 = {"Indian National Congress", "Samajwadi Party", "All India Trinamool Congress",
           "Dravida Munnetra Kazhagam", "Communist Party of India  (Marxist)", "Rashtriya Janata Dal",
           "Shiv Sena (Uddhav Balasaheb Thackrey)", "Aam Aadmi Party",
           "Nationalist Congress Party – Sharadchandra Pawar", "Communist Party of India", "Jharkhand Mukti Morcha",
           "Communist Party of India  (Marxist-Leninist)  (Liberation)", "Indian Union Muslim League",
           "Viduthalai Chiruthaigal Katchi", "Jammu & Kashmir National Conference", "Rashtriya Loktantrik Party",
           "Revolutionary Socialist Party", "Marumalarchi Dravida Munnetra Kazhagam", "Kerala Congress",
           "Kerala Congress  (M)", "Vikassheel Insaan Party", "Bharat Adivasi Party", "All India Forward Bloc",
           "Jammu & Kashmir Peoples Democratic Party", "Kongunadu Makkal Desia Katchi"}
KERALA_LDF = {"Communist Party of India  (Marxist)", "Communist Party of India", "Kerala Congress  (M)"}
WB_LEFTINC = {"Indian National Congress", "Communist Party of India  (Marxist)", "Communist Party of India",
              "Revolutionary Socialist Party", "All India Forward Bloc"}


def front24(state, party, cand, pc):
    if party in NDA24:
        return "NDA"
    if party in INDIA24:
        if state == "Kerala":
            return "INDIA:LDF" if party in KERALA_LDF else "INDIA:UDF"
        if state == "West Bengal":
            return "INDIA:Left-INC" if party in WB_LEFTINC else "INDIA:AITC"
        if state == "Punjab":
            return "INDIA:AAP" if party == "Aam Aadmi Party" else "INDIA:INC"
        if state == "Jammu & Kashmir" and party == "Jammu & Kashmir Peoples Democratic Party":
            return "INDIA:PDP"  # nominal INDIA member that fought NC/INC
        return "INDIA"
    if party in ("Independent", "None of the Above"):
        return f"IND:{pc}:{cand}" if party == "Independent" else "NOTA"
    return f"OTH:{party}"


NDA14 = {"Bharatiya Janata Party", "Shivsena", "Telugu Desam", "Lok Jan Shakti Party", "Shiromani Akali Dal",
         "Rashtriya Lok Samta Party", "Apna Dal", "Pattali Makkal Katchi", "Desiya Murpokku Dravida Kazhagam",
         "Marumalarchi Dravida Munnetra Kazhagam", "Swabhimani Paksha", "Rashtriya Samaj Paksha",
         "Naga Peoples Front", "National Peoples Party", "All India N.R. Congress", "Republican Party of India (A)"}
UPA14 = {"Indian National Congress", "Nationalist Congress Party", "Rashtriya Janata Dal", "Jharkhand Mukti Morcha",
         "Indian Union Muslim League", "Kerala Congress  (M)", "Revolutionary Socialist Party", "Rashtriya Lok Dal",
         "Mahan Dal", "Socialist Janata (Democratic)"}


def front14(state, party, cand, pc):
    if party in NDA14:
        return "NDA"
    if party in UPA14:
        return "UPA"
    if party in ("Independent", "None of the Above"):
        return f"IND:{pc}:{cand}" if party == "Independent" else "NOTA"
    return f"OTH:{party}"


def bloc(front):
    return "NDA" if front.startswith("NDA") else ("INDIA" if front.startswith("INDIA") else "OTH")


# ----------------------------------------------------------------------------
# 2. 2024 results  (PC level, final count; Surat uncontested -> BJP)
# ----------------------------------------------------------------------------
def load_2024():
    d = pd.read_csv(os.path.join(RAW, "ie24_final.csv"), low_memory=False)
    # The time-wise scrape labels ECI code S01 rows (Araku, Andhra Pradesh) as "Andaman & Nicobar" (U01).
    an = d.st_name.str.upper().str.startswith("ANDAMAN")
    d.loc[an, "st_name"] = "ANDHRA PRADESH"
    d.loc[an, "pc_name"] = "Araku (ST)"
    d["state"] = d.st_name.map(norm_state)
    # Real Andaman & Nicobar result from the arjunswaj scrape of the same ECI pages
    a = pd.read_csv(os.path.join(RAW, "elections/election_results.csv"), header=None,
                    names=["i", "sc", "st", "pc", "rank", "candidate_name", "party", "evm", "postal", "total_votes", "pct"])
    a = a[a.st.str.upper().str.startswith("ANDAMAN")].assign(state="Andaman & Nicobar Islands", pc_no=1,
                                                             pc_name="Andaman & Nicobar Islands")
    d = pd.concat([d, a[["state", "pc_no", "pc_name", "candidate_name", "party", "total_votes"]]], ignore_index=True)
    d["tv"] = pd.to_numeric(d.total_votes, errors="coerce").fillna(0)
    d["front"] = [front24(s, p, c, n) for s, p, c, n in zip(d.state, d.party, d.candidate_name, d.pc_no)]
    # Surat (Gujarat PC 24) was declared unopposed for BJP; no votes were cast.
    if not ((d.state == "Gujarat") & (d.pc_no == 24)).any():
        d = pd.concat([d, pd.DataFrame([{"state": "Gujarat", "pc_no": 24, "pc_name": "Surat",
                                          "candidate_name": "MUKESH DALAL", "party": "Bharatiya Janata Party",
                                          "tv": 1.0, "front": "NDA"}])], ignore_index=True)
    return d


def load_2014():
    d = pd.read_csv(os.path.join(RAW, "india-election-data/parliament-elections/election2014/eci-candidate-wise.csv"))
    d["state"] = d.State.map(norm_state)
    d["pc_no"] = d["Constituency-code"].astype(int)
    # bifurcated AP: PCs 1-17 -> Telangana, 18-42 -> AP (renumbered 1-25)
    ap = d.state == "Andhra Pradesh"
    d.loc[ap & (d.pc_no <= 17), "state"] = "Telangana"
    d.loc[ap & (d.pc_no > 17), "pc_no"] -= 17
    # DNH (U03) and Daman & Diu (U04) -> merged UT PCs 1 and 2
    dd = d.State.str.upper().str.startswith("DAMAN")
    d.loc[dd, "pc_no"] = 2
    d["front"] = [front14(s, p, c, n) for s, p, c, n in zip(d.state, d.Party, d.Candidate, d.pc_no)]
    d["tv"] = d.Votes.astype(float)
    return d


def pc_front_table(d):
    t = d.groupby(["state", "pc_no", "front"]).tv.sum().reset_index()
    return t


def winners(t):
    w = t.sort_values("tv", ascending=False).groupby(["state", "pc_no"]).head(2)
    rows = []
    for (s, n), g in w.groupby(["state", "pc_no"]):
        g = g.sort_values("tv", ascending=False)
        tot = t[(t.state == s) & (t.pc_no == n)].tv.sum()
        rows.append(dict(state=s, pc_no=n, winner=g.front.iloc[0], runner=g.front.iloc[1] if len(g) > 1 else "",
                         margin_pct=100 * (g.tv.iloc[0] - (g.tv.iloc[1] if len(g) > 1 else 0)) / max(tot, 1)))
    return pd.DataFrame(rows)


# ----------------------------------------------------------------------------
# 3. Seat allocation scenarios (state level)
# ----------------------------------------------------------------------------
def alloc(weights, total, lo=None, hi=None):
    """Largest-remainder apportionment with per-unit integer bounds.
    Continuous step: find lambda s.t. sum(clip(lambda*w, lo, hi)) == total (bisection),
    then floor and hand out remaining seats by largest fractional part (respecting hi)."""
    w = np.asarray(weights, float)
    n = len(w)
    lo = np.zeros(n) if lo is None else np.asarray(lo, float)
    hi = np.full(n, np.inf) if hi is None else np.asarray(hi, float)
    assert lo.sum() <= total <= hi.sum()
    a, b = 0.0, total / w.sum() * 10 + 1
    for _ in range(200):
        m = (a + b) / 2
        if np.clip(m * w, lo, hi).sum() > total:
            b = m
        else:
            a = m
    q = np.clip(a * w, lo, hi)
    s = np.maximum(np.floor(q + 1e-9), lo)
    rem = int(round(total - s.sum()))
    frac = q - s
    order = np.argsort(-frac)
    i = 0
    while rem > 0:
        j = order[i % n]
        if s[j] < hi[j]:
            s[j] += 1
            rem -= 1
        i += 1
    return s.astype(int)


def scenarios(cur):
    pop = REF.loc[cur.index, "pop2011"].values
    s0 = cur.values
    sc = pd.DataFrame(index=cur.index)
    sc["current_543"] = s0
    # Official Nov-2026 design (as reported): every State/UT +50%. Rounding rule not in public domain.
    sc["G_uniform50_ceil"] = np.ceil(1.5 * s0).astype(int)
    sc["G_uniform50_floor"] = np.floor(1.5 * s0).astype(int)
    sc["P_prorata_850"] = alloc(s0, 850, lo=np.ones(len(s0)))
    # Scenario A: strict proportionality to Census 2011, 850 seats, minimum 1 per State/UT
    sc["A_pop2011_850"] = alloc(pop, 850, lo=np.ones(len(s0)))
    sc["A_pop2011_543"] = alloc(pop, 543, lo=np.ones(len(s0)))
    # Variant: strict proportionality but no State/UT may fall below current seats (Carnegie-style no-loss)
    sc["A_noloss_850"] = alloc(pop, 850, lo=s0)
    # Scenario B: keep 1971-based 543 as a base; distribute the 307 new seats by Census-2011 population
    sc["B_base_plus_pop"] = s0 + alloc(pop, 850 - 543)
    # Scenario C: bounded proportionality: population-based, but each unit's growth multiplier is
    # constrained to [1.40, 1.75] of current seats (national average 1.565); min 1, single-seat units 1-2.
    lo = np.maximum(1, np.ceil(1.40 * s0 - 1e-9))
    hi = np.maximum(2, np.floor(1.75 * s0 + 1e-9))
    sc["C_bounded_850"] = alloc(pop, 850, lo=lo, hi=hi)
    return sc


SCEN_LABEL = {
    "current_543": "Current (1971-based, 543)",
    "G_uniform50_ceil": "Govt Nov-2026 design: +50% each State/UT, rounded up (824)",
    "G_uniform50_floor": "Govt design, rounded down (805)",
    "P_prorata_850": "Pure pro-rata to exactly 850 (shares frozen)",
    "A_pop2011_850": "Scenario A: strict population (Census 2011), 850",
    "A_pop2011_543": "Strict population (Census 2011), fixed 543",
    "A_noloss_850": "Strict population with no-loss floor, 850",
    "B_base_plus_pop": "Scenario B: 543 base + 307 new seats by population",
    "C_bounded_850": "Scenario C: bounded proportionality [1.40x-1.75x], 850",
}


# ----------------------------------------------------------------------------
# 4. Building blocks: assembly segments with 2014 electors + 2024/2014 front votes
# ----------------------------------------------------------------------------
PC_LEVEL_STATES = {"Assam", "Jammu & Kashmir", "Ladakh"}  # boundaries redrawn 2022-23; AC rolls not comparable


def load_ac_units():
    r = pd.read_csv(os.path.join(RAW, "india-election-data/constituencies/2014-electoral-rolls.csv"), thousands=",")
    r.columns = [c.strip() for c in r.columns]
    cols = ["Above 18 Male", "Above 18 Female", "Above 18 Others", "18-19 Male", "18-19 Female", "18-19 Others"]
    r["electors14"] = r[cols].apply(pd.to_numeric, errors="coerce").fillna(0).sum(axis=1)
    r["state"] = r.STATE.map(norm_state)
    r["pc_no"] = r.PC_NO.astype(int)
    r["ac_no"] = r.AC_NO.astype(int)
    ap = r.state == "Andhra Pradesh"
    ts = ap & (r.pc_no <= 17)
    r.loc[ts, "state"] = "Telangana"
    r.loc[ap & ~ts, "pc_no"] -= 17
    r["ac_no_orig"] = r.ac_no
    r.loc[ap & ~ts, "ac_no"] -= 119
    r.loc[r.STATE.str.upper().str.startswith("DAMAN"), "pc_no"] = 2
    r.loc[r.STATE.str.upper().str.startswith("DAMAN"), "ac_no"] = 1000 + r.loc[r.STATE.str.upper().str.startswith("DAMAN"), "ac_no"]
    r["ac_type"] = r.AC_TYPE.fillna("").astype(str).str.strip().str.upper()
    r["pc_type"] = r.PC_TYPE.fillna("").astype(str).str.strip().str.upper()
    r = r[~r.state.isin(PC_LEVEL_STATES)]
    return r[["state", "pc_no", "PC_NAME", "pc_type", "ac_no", "ac_no_orig", "AC_NAME", "ac_type", "electors14", "STATE"]]


def booth_ac_deviation(state, fname, front_fn):
    """2014 AC-level NDA share minus PC-level NDA share (UP, Gujarat booth data)."""
    nda_l = {p.lower() for p in NDA14}
    parts = []
    for ch in pd.read_csv(os.path.join(RAW, "booth", fname), usecols=["pc", "ac", "party", "votes"],
                          dtype=str, chunksize=400000):
        ch["votes"] = pd.to_numeric(ch.votes, errors="coerce").fillna(0)
        ch["pc"] = pd.to_numeric(ch.pc, errors="coerce")
        ch["ac"] = pd.to_numeric(ch.ac, errors="coerce")
        ch["nda"] = ch.party.astype(str).str.lower().isin(nda_l)
        ch["nv"] = ch.votes * ch.nda
        parts.append(ch.groupby(["pc", "ac"])[["nv", "votes"]].sum())
    ac = pd.concat(parts).groupby(level=[0, 1]).sum().reset_index().rename(columns={"nv": "nda", "votes": "tot"})
    pc = ac.groupby("pc")[["nda", "tot"]].sum()
    ac["dev"] = ac.nda / ac.tot - ac.pc.map(pc.nda / pc.tot)
    ac["state"] = state
    return ac.rename(columns={"pc": "pc_no", "ac": "ac_no"})[["state", "pc_no", "ac_no", "dev", "nda", "tot"]]


def build_units(t24, t14):
    """Return unit table + dict of per-unit front-vote vectors for 2024 and 2014."""
    ac = load_ac_units()
    pcw = ac.groupby(["state", "pc_no"]).electors14.sum().rename("pc_el").reset_index()
    ac = ac.merge(pcw, on=["state", "pc_no"])
    ac["w_in_pc"] = ac.electors14 / ac.pc_el
    devs = pd.concat([booth_ac_deviation("Uttar Pradesh", "uttar-pradesh.csv", front14),
                      booth_ac_deviation("Gujarat", "gujarat.csv", front14)])
    ac = ac.merge(devs[["state", "pc_no", "ac_no", "dev"]], on=["state", "pc_no", "ac_no"], how="left")
    units = []
    v24, v14 = {}, {}
    g24 = {k: g.set_index("front").tv for k, g in t24.groupby(["state", "pc_no"])}
    g14 = {k: g.set_index("front").tv for k, g in t14.groupby(["state", "pc_no"])}
    for r in ac.itertuples():
        uid = f"{r.state}|AC{r.ac_no}"
        key = (r.state, r.pc_no)
        base = g24[key] * r.w_in_pc
        if not np.isnan(r.dev if r.dev is not None else np.nan):
            tot = base.sum()
            sh = base / tot
            nda = sh[sh.index.str.startswith("NDA")].sum()
            new_nda = min(max(nda + r.dev, 0.0), 1.0)
            oth = sh[~sh.index.str.startswith("NDA")]
            scale_o = (1 - new_nda) / oth.sum() if oth.sum() > 0 else 0
            sh = pd.concat([sh[sh.index.str.startswith("NDA")] * (new_nda / nda if nda > 0 else 0), oth * scale_o])
            base = sh * tot
        v24[uid] = base
        v14[uid] = g14[key] * r.w_in_pc if key in g14 else None
        units.append(dict(uid=uid, state=r.state, pc_no=r.pc_no, pc_name=r.PC_NAME.title(), pc_type=r.pc_type,
                          ac_no=r.ac_no, ac_no_orig=r.ac_no_orig, ac_name=str(r.AC_NAME).title(), ac_type=r.ac_type,
                          weight=r.electors14, order=r.ac_no, ac_dev_applied=not pd.isna(r.dev)))
    # PC-level units for Assam, J&K, Ladakh (2024 boundaries; weight = 2024 votes polled)
    for (s, n), g in t24.groupby(["state", "pc_no"]):
        if s in PC_LEVEL_STATES:
            uid = f"{s}|PC{n}"
            v24[uid] = g.set_index("front").tv
            v14[uid] = None
            units.append(dict(uid=uid, state=s, pc_no=n, pc_name="", pc_type="", ac_no=np.nan, ac_no_orig=np.nan,
                              ac_name="", ac_type="", weight=g.tv.sum(), order=n, ac_dev_applied=False))
    U = pd.DataFrame(units)
    return U, v24, v14


# ----------------------------------------------------------------------------
# 5. Illustrative constituency builder
# ----------------------------------------------------------------------------
def build_constituencies(U, nseats, weight_col="weight"):
    """Cut each state's segments (in delimitation serial order) into N equal-weight contiguous runs.
    A segment can be split fractionally between two consecutive new constituencies."""
    out = []
    for s, g in U.groupby("state"):
        N = int(nseats.get(s, 0))
        if N == 0:
            continue
        g = g.sort_values("order")
        w = g[weight_col].values.astype(float)
        W = w.sum()
        tgt = W / N
        k, acc = 0, 0.0
        pieces = [[] for _ in range(N)]
        for uid, wi in zip(g.uid.values, w):
            left = wi
            while left > 1e-9:
                room = tgt - acc
                take = left if k == N - 1 else max(min(room, left), 0.0)
                if take <= 1e-12:  # current constituency full (float residue) -> advance
                    k = min(k + 1, N - 1)
                    acc = 0.0
                    continue
                pieces[k].append((uid, take / wi))
                acc += take
                left -= take
                if acc >= tgt - 1e-6 and k < N - 1:
                    k += 1
                    acc = 0.0
        for i, p in enumerate(pieces):
            out.append(dict(state=s, seq=i + 1, pieces=p))
    return out


def evaluate(cons, U, v24, v14, swing=None):
    Ui = U.set_index("uid")
    rows = []
    for c in cons:
        s = c["state"]
        vec = defaultdict(float)
        vec14 = defaultdict(float)
        has14 = True
        parents = defaultdict(float)
        el = 0.0
        sc_w = st_w = 0.0
        for uid, f in c["pieces"]:
            u = Ui.loc[uid]
            for fr, v in v24[uid].items():
                vec[fr] += f * v
            if v14[uid] is None:
                has14 = False
            else:
                for fr, v in v14[uid].items():
                    vec14[fr] += f * v
            wt = f * u.weight
            el += wt
            parents[int(u.pc_no)] += wt
            sc_w += wt * (u.ac_type == "SC")
            st_w += wt * (u.ac_type == "ST")
        ser = pd.Series(vec)
        ser = ser.drop(labels=[x for x in ser.index if x == "NOTA"], errors="ignore")
        tot = ser.sum()
        sh = ser / tot * 100
        if swing is not None:
            x = swing(s)
            if x:
                nda = sh.get("NDA", 0.0)
                d = min(x, nda) if x > 0 else x  # x>0 = NDA loses x points
                sh["NDA"] = nda - d
                opp = sh.drop("NDA").idxmax()
                sh[opp] += d
        sh = sh.sort_values(ascending=False)
        win, run = sh.index[0], sh.index[1] if len(sh) > 1 else ""
        r = dict(state=s, seq=c["seq"], electors14_proxy=round(el), n_pieces=len(c["pieces"]),
                 nda_pct=round(sh.get("NDA", 0.0), 2),
                 india_pct=round(sh[[i for i in sh.index if i.startswith("INDIA")]].sum(), 2),
                 top_india_front=next((i for i in sh.index if i.startswith("INDIA")), ""),
                 winner_front=win, winner_bloc=bloc(win), runner_front=run,
                 margin_pct=round(sh.iloc[0] - (sh.iloc[1] if len(sh) > 1 else 0), 2),
                 sc_segment_share=round(sc_w / el, 3) if el else 0, st_segment_share=round(st_w / el, 3) if el else 0,
                 parents=parents)
        if has14 and vec14:
            s14 = pd.Series(vec14).drop(labels=["NOTA"], errors="ignore")
            s14 = s14 / s14.sum() * 100
            r.update(nda14_pct=round(s14.get("NDA", 0), 2), upa14_pct=round(s14.get("UPA", 0), 2),
                     winner14=s14.idxmax())
        rows.append(r)
    return pd.DataFrame(rows)


def assign_reserved(df, U, nseats):
    """SC/ST counts per state from Census-2011 shares (Art. 330); seats with the highest share of
    SC-/ST-reserved 2008 assembly segments get the reservation (proxy for SC/ST concentration)."""
    df = df.copy()
    df["reserved"] = "GEN"
    for s, g in df.groupby("state"):
        N = len(g)
        stp, scp = REF.loc[s, "st_pct_2011"], REF.loc[s, "sc_pct_2011"]
        kst = int(round(N * (0 if pd.isna(stp) else stp) / 100))
        ksc = int(round(N * (0 if pd.isna(scp) else scp) / 100))
        if s in PC_LEVEL_STATES or g.st_segment_share.sum() + g.sc_segment_share.sum() == 0:
            continue  # no segment-level reservation data; leave as GEN and report counts only
        idx_st = g.sort_values("st_segment_share", ascending=False).index[:kst]
        df.loc[idx_st, "reserved"] = "ST"
        rest = g.drop(idx_st)
        idx_sc = rest.sort_values("sc_segment_share", ascending=False).index[:ksc]
        df.loc[idx_sc, "reserved"] = "SC"
    return df


# ----------------------------------------------------------------------------
# 6. Main
# ----------------------------------------------------------------------------
def main():
    d24 = load_2024()
    d14 = load_2014()
    t24, t14 = pc_front_table(d24), pc_front_table(d14)
    # Surat 2024 was uncontested (no poll). For vote reconstruction we proxy it with its 2014 result
    # (BJP vs INC), relabelled to 2024 fronts (UPA->INDIA). Seat outcome (BJP) is unaffected.
    s14 = t14[(t14.state == "Gujarat") & (t14.pc_no == 24)].copy()
    s14["front"] = s14.front.replace({"UPA": "INDIA"})
    t24 = pd.concat([t24[~((t24.state == "Gujarat") & (t24.pc_no == 24))], s14], ignore_index=True)
    w24 = winners(t24)
    w24["bloc"] = w24.winner.map(bloc)
    actual = w24.groupby(["state", "bloc"]).size().unstack(fill_value=0)
    print("Actual 2024 (front model):", w24.bloc.value_counts().to_dict())
    cur = w24.groupby("state").size()
    cur = cur.reindex(STATES)
    assert cur.sum() == 543, cur.sum()

    # ---------------- allocations
    sc = scenarios(cur)
    sc.to_csv(os.path.join(OUT, "allocation_raw.csv"))
    pop = REF.loc[sc.index, "pop2011"]
    long = []
    for col in sc.columns:
        tot = sc[col].sum()
        for s in sc.index:
            long.append(dict(state=s, region=REF.loc[s, "region"], scenario=col, scenario_label=SCEN_LABEL[col],
                             current_seats=sc.loc[s, "current_543"], seats=sc.loc[s, col],
                             change=sc.loc[s, col] - sc.loc[s, "current_543"],
                             pct_change=round(100 * (sc.loc[s, col] / sc.loc[s, "current_543"] - 1), 1),
                             pop2011_per_mp=round(pop[s] / sc.loc[s, col]),
                             share_pct=round(100 * sc.loc[s, col] / tot, 3),
                             share_change_pp=round(100 * sc.loc[s, col] / tot - 100 * sc.loc[s, "current_543"] / 543, 3),
                             house_size=tot))
    L = pd.DataFrame(long)
    L.to_csv(os.path.join(OUT, "allocation_scenarios_long.csv"), index=False)
    print(sc.sum())

    # ---------------- units and constituencies
    U, v24, v14 = build_units(t24, t14)
    U.drop(columns=[]).to_csv(os.path.join(OUT, "building_blocks_assembly_segments.csv"), index=False)

    pc_names = d24.groupby(["state", "pc_no"]).pc_name.first().to_dict()
    pc_win = {(r.state, r.pc_no): r.winner for r in w24.itertuples()}

    def run(colname, swing=None, weight_col="weight", tag=None, Uuse=None):
        Uu = U if Uuse is None else Uuse
        cons = build_constituencies(Uu, sc[colname].to_dict(), weight_col)
        df = evaluate(cons, Uu, v24, v14, swing)
        df["scenario"] = colname
        return df, cons

    # Validation: rebuild the 543 seats with the same cutter (method-noise test)
    val, _ = run("current_543")
    val_counts = val.winner_bloc.value_counts().to_dict()
    print("Rebuilt-543 validation:", val_counts)

    results = {}
    S = {}
    main_scen = ["current_543", "G_uniform50_ceil", "G_uniform50_floor", "P_prorata_850", "A_pop2011_850",
                 "A_pop2011_543", "A_noloss_850", "B_base_plus_pop", "C_bounded_850"]
    swings = {
        "S1_no_change": None,
        "S2a_NDA_minus3_uniform": lambda s: 3.0,
        "S2b_NDA_minus5_uniform": lambda s: 5.0,
        "S2c_NDA_plus3_uniform": lambda s: -3.0,
        "S2d_regional_south_anti_north_pro": lambda s: 4.0 if REF.loc[s, "region"] == "South" else (
            -2.0 if REF.loc[s, "region"] == "Hindi heartland" else 0.0),
        "S2e_regional_heartland_anti": lambda s: 4.0 if REF.loc[s, "region"] == "Hindi heartland" else 0.0,
    }
    summ = []
    state_rows = []
    for col in main_scen:
        for sname, fn in swings.items():
            df, cons = run(col, fn)
            if sname == "S1_no_change":
                S[col] = (df, cons)
            c = df.winner_bloc.value_counts()
            summ.append(dict(scenario=col, simulation=sname, seats=len(df), NDA=c.get("NDA", 0),
                             INDIA=c.get("INDIA", 0), OTH=c.get("OTH", 0),
                             NDA_share=round(100 * c.get("NDA", 0) / len(df), 2),
                             INDIA_share=round(100 * c.get("INDIA", 0) / len(df), 2)))
            for s, g in df.groupby("state"):
                cc = g.winner_bloc.value_counts()
                state_rows.append(dict(scenario=col, simulation=sname, state=s, seats=len(g), NDA=cc.get("NDA", 0),
                                       INDIA=cc.get("INDIA", 0), OTH=cc.get("OTH", 0)))
    # actual 543 under the same swings, PC level (structural comparator)
    for sname, fn in swings.items():
        rows = []
        for (s, n), g in t24.groupby(["state", "pc_no"]):
            sh = g.set_index("front").tv.drop(labels=["NOTA"], errors="ignore")
            sh = sh / sh.sum() * 100
            if fn and fn(s):
                x = fn(s)
                nda = sh.get("NDA", 0.0)
                dd = min(x, nda) if x > 0 else x
                sh["NDA"] = nda - dd
                sh[sh.drop("NDA").idxmax()] += dd
            rows.append(dict(state=s, b=bloc(sh.idxmax())))
        r = pd.DataFrame(rows)
        c = r.b.value_counts()
        summ.append(dict(scenario="actual_2024_PCs", simulation=sname, seats=len(r), NDA=c.get("NDA", 0),
                         INDIA=c.get("INDIA", 0), OTH=c.get("OTH", 0),
                         NDA_share=round(100 * c.get("NDA", 0) / len(r), 2),
                         INDIA_share=round(100 * c.get("INDIA", 0) / len(r), 2)))
        for s, g in r.groupby("state"):
            cc = g.b.value_counts()
            state_rows.append(dict(scenario="actual_2024_PCs", simulation=sname, state=s, seats=len(g),
                                   NDA=cc.get("NDA", 0), INDIA=cc.get("INDIA", 0), OTH=cc.get("OTH", 0)))

    # ---------------- Simulation 3: demographic update of intra-state weights
    # proxy for 2014->2024 population growth: change in votes polled per PC relative to the state's change
    v24pc = t24[t24.front != "NOTA"].groupby(["state", "pc_no"]).tv.sum()
    v14pc = t14[t14.front != "NOTA"].groupby(["state", "pc_no"]).tv.sum()
    g = (v24pc / v14pc).rename("g").reset_index()
    st = g.groupby("state").g.median().rename("gs")
    g = g.merge(st, on="state")
    g["rel"] = (g.g / g.gs).clip(0.6, 1.8)
    g.loc[g.state.isin(PC_LEVEL_STATES), "rel"] = 1.0  # 2014 and 2024 PCs not comparable (2022-23 redraw)
    U3 = U.merge(g[["state", "pc_no", "rel"]], on=["state", "pc_no"], how="left")
    U3["rel"] = U3.rel.fillna(1.0)
    U3["weight_growth"] = U3.weight * U3.rel
    for col in ["current_543", "G_uniform50_ceil", "A_pop2011_850"]:
        df, _ = run(col, None, "weight_growth", Uuse=U3)
        c = df.winner_bloc.value_counts()
        summ.append(dict(scenario=col, simulation="S3_intrastate_growth_weights", seats=len(df), NDA=c.get("NDA", 0),
                         INDIA=c.get("INDIA", 0), OTH=c.get("OTH", 0),
                         NDA_share=round(100 * c.get("NDA", 0) / len(df), 2),
                         INDIA_share=round(100 * c.get("INDIA", 0) / len(df), 2)))
        for s, gg in df.groupby("state"):
            cc = gg.winner_bloc.value_counts()
            state_rows.append(dict(scenario=col, simulation="S3_intrastate_growth_weights", state=s, seats=len(gg),
                                   NDA=cc.get("NDA", 0), INDIA=cc.get("INDIA", 0), OTH=cc.get("OTH", 0)))
    U3[["state", "pc_no", "rel"]].drop_duplicates().to_csv(os.path.join(OUT, "sim3_pc_relative_growth_proxy.csv"),
                                                          index=False)

    pd.DataFrame(summ).to_csv(os.path.join(OUT, "simulation_summary.csv"), index=False)
    pd.DataFrame(state_rows).to_csv(os.path.join(OUT, "simulation_by_state.csv"), index=False)

    # ---------------- constituency databases (S1) with reservation + parent detail
    def finish(col):
        df, cons = S[col]
        df = assign_reserved(df, U, sc[col].to_dict())
        Ui = U.set_index("uid")
        prow = []
        for i, (r, c) in enumerate(zip(df.itertuples(), cons)):
            tot = sum(r.parents.values())
            par = sorted(r.parents.items(), key=lambda x: -x[1])
            desc = "; ".join(f"{pc_names.get((r.state, p), p)} ({100 * w / tot:.0f}%)" for p, w in par)
            pw = [pc_win.get((r.state, p), "") for p, _ in par]
            maj_parent_bloc = bloc(pw[0]) if pw else ""
            acs = [Ui.loc[u].ac_name for u, f in c["pieces"] if f > 0.05 and Ui.loc[u].ac_name]
            prow.append(dict(parent_pcs=desc, parent_count=len(par), majority_parent_2024_winner=pw[0] if pw else "",
                             parent_winners_differ=len(set(map(bloc, pw))) > 1,
                             flips_vs_majority_parent=bloc(r.winner_front) != maj_parent_bloc,
                             assembly_segments=", ".join(acs[:12]) + (" ..." if len(acs) > 12 else "")))
        df = pd.concat([df.drop(columns=["parents"]).reset_index(drop=True), pd.DataFrame(prow)], axis=1)
        df.insert(0, "new_pc_id", [f"{col}:{REF.loc[s, 'region'][:3].upper()}:{s[:14]}:{q:03d}"
                                   for s, q in zip(df.state, df.seq)])
        return df

    db = {}
    for col in ["current_543", "G_uniform50_ceil", "A_pop2011_850", "B_base_plus_pop", "C_bounded_850"]:
        db[col] = finish(col)
        db[col].to_csv(os.path.join(OUT, f"constituencies_{col}.csv"), index=False)
    # persist pieces for mapping
    for col in ["G_uniform50_ceil", "A_pop2011_850", "current_543", "B_base_plus_pop", "C_bounded_850"]:
        _, cons = S[col]
        rows = [dict(state=c["state"], seq=c["seq"], uid=u, frac=f) for c in cons for u, f in c["pieces"]]
        pd.DataFrame(rows).to_csv(os.path.join(OUT, f"pieces_{col}.csv"), index=False)

    # ---------------- reserved seat counts by state
    res = []
    for s in sc.index:
        cur_sc = int(((U.state == s) & (U.pc_type == "SC")).groupby(U.pc_no).any().sum()) if s not in PC_LEVEL_STATES else None
        row = dict(state=s, sc_pct_2011=REF.loc[s, "sc_pct_2011"], st_pct_2011=REF.loc[s, "st_pct_2011"])
        for col in ["current_543", "G_uniform50_ceil", "A_pop2011_850"]:
            N = sc.loc[s, col]
            row[f"{col}_SC_2011basis"] = int(round(N * (REF.loc[s, 'sc_pct_2011'] or 0) / 100)) if not pd.isna(REF.loc[s, 'sc_pct_2011']) else None
            row[f"{col}_ST_2011basis"] = int(round(N * (REF.loc[s, 'st_pct_2011'] or 0) / 100)) if not pd.isna(REF.loc[s, 'st_pct_2011']) else None
        res.append(row)
    cats = U.drop_duplicates(["state", "pc_no"])[["state", "pc_no", "pc_type"]]
    cur_counts = cats.groupby("state").pc_type.value_counts().unstack(fill_value=0)
    R = pd.DataFrame(res).set_index("state")
    R["current_SC_seats_2008"] = cur_counts.get("SC")
    R["current_ST_seats_2008"] = cur_counts.get("ST")
    R.to_csv(os.path.join(OUT, "reserved_seats_by_state.csv"))

    # ---------------- structural decomposition (state-share effect, no redistricting)
    seatshare = w24.groupby("state").bloc.value_counts(normalize=True).unstack(fill_value=0).reindex(STATES).fillna(0)
    dec = []
    for col in sc.columns:
        n = sc[col]
        dec.append(dict(scenario=col, house=n.sum(), NDA_expected=round((n * seatshare.NDA).sum(), 1),
                        INDIA_expected=round((n * seatshare.INDIA).sum(), 1),
                        OTH_expected=round((n * seatshare.OTH).sum(), 1),
                        NDA_share_pct=round(100 * (n * seatshare.NDA).sum() / n.sum(), 2),
                        INDIA_share_pct=round(100 * (n * seatshare.INDIA).sum() / n.sum(), 2)))
    pd.DataFrame(dec).to_csv(os.path.join(OUT, "structural_state_share_effect_2024.csv"), index=False)
    seatshare.to_csv(os.path.join(OUT, "seatshare_2024_by_state.csv"))

    # 2014 seat shares (NDA vs others) for the same decomposition on a different baseline
    w14 = winners(t14)
    w14["bloc"] = w14.winner.map(lambda f: "NDA" if f == "NDA" else ("UPA" if f == "UPA" else "OTH"))
    ss14 = w14.groupby("state").bloc.value_counts(normalize=True).unstack(fill_value=0).reindex(STATES).fillna(0)
    print("2014 front model:", w14.bloc.value_counts().to_dict())
    ss14.to_csv(os.path.join(OUT, "seatshare_2014_by_state.csv"))

    # ---------------- per-state vote shares 2024 / 2014
    def vs(t, fn):
        x = t[t.front != "NOTA"].copy()
        x["b"] = x.front.map(fn)
        return (x.groupby(["state", "b"]).tv.sum() / x.groupby("state").tv.sum() * 100).unstack(fill_value=0)

    vs24 = vs(t24, bloc)
    vs14 = vs(t14, lambda f: "NDA" if f == "NDA" else ("UPA" if f == "UPA" else "OTH"))
    hist = pd.DataFrame(index=STATES)
    hist["seats_2024"] = cur
    for b in ["NDA", "INDIA", "OTH"]:
        hist[f"{b}_seats_2024"] = actual.get(b, 0).reindex(STATES).fillna(0).astype(int)
        hist[f"{b}_votepct_2024"] = vs24.get(b, 0).reindex(STATES).round(2)
    a14 = w14.groupby(["state", "bloc"]).size().unstack(fill_value=0)
    for b in ["NDA", "UPA", "OTH"]:
        hist[f"{b}_seats_2014"] = a14.get(b, 0).reindex(STATES).fillna(0).astype(int)
        hist[f"{b}_votepct_2014"] = vs14.get(b, 0).reindex(STATES).round(2)
    # BJP and INC party-level
    for yr, d, pcol in [(2024, d24, "party"), (2014, d14, "Party")]:
        x = d.copy()
        x = x[x[pcol] != "None of the Above"]
        tot = x.groupby("state").tv.sum()
        for p, lab in [("Bharatiya Janata Party", "BJP"), ("Indian National Congress", "INC")]:
            hist[f"{lab}_votepct_{yr}"] = (x[x[pcol] == p].groupby("state").tv.sum() / tot * 100).reindex(STATES).round(2)
    hist.to_csv(os.path.join(OUT, "historical_state_results_2014_2024.csv"))

    # national vote shares
    nat = {}
    for yr, t, fn in [(2024, t24, bloc), (2014, t14, lambda f: "NDA" if f == "NDA" else ("UPA" if f == "UPA" else "OTH"))]:
        x = t[t.front != "NOTA"].copy()
        x["b"] = x.front.map(fn)
        nat[yr] = (x.groupby("b").tv.sum() / x.tv.sum() * 100).round(2).to_dict()
    json.dump(dict(national_vote_share=nat, actual2024=w24.bloc.value_counts().to_dict(),
                   actual2014=w14.bloc.value_counts().to_dict(), rebuilt543=val_counts),
              open(os.path.join(OUT, "national_summary.json"), "w"), indent=1, default=int)
    print(json.dumps(nat))


if __name__ == "__main__":
    main()
