#!/usr/bin/env python3
"""Synthetic data generator for the `power_quality_audit` scenario.

Produces `scenarios/power_quality_audit/sample_data/power_quality_audit.csv`: one row per 30-minute interval of a
one-week power-quality logging campaign at 24 installations audited by **Watt Audit Engineering**, a fictional
energy-efficiency engineering firm. The question: *will this installation have a power-quality event in the next two
hours* (a reactive-energy penalty, voltage harmonics over the limit, phase unbalance or a voltage dip)? Over the week,
the sites that keep flagging are the ones that need a capacitor bank, a detuned / harmonic filter or a load rebalance.

Inspired by the field experience of the framework's author, Ángel Martínez Tenor, as R&D and quality manager at an
energy-efficiency engineering firm (2010-2011), where audits included power-quality analysis of more than fifty
installations, each logged continuously for at least a week. Anonymised and fully synthetic: no company, client,
site, meter or measurement from that work is used; every relation below is textbook electrical engineering with
round illustrative numbers.

Model (per site, interval by interval):
  - Each site has a type (office, hospital, school, hotel, light industry, shopping centre) that sets its weekly load
    profile, its share of non-linear loads (LED drivers, IT, variable-speed drives) and of motor loads (HVAC, pumps,
    machinery), plus a contracted power, a network impedance and a compensation choice: no capacitor bank, a fixed one,
    or an automatic (stepped) one.
  - Load follows the type's hours, the weekday and the outdoor temperature (HVAC). Power factor falls with motor load
    without compensation; a fixed bank over-compensates at low load and, with many non-linear loads, resonates and
    amplifies voltage harmonics; an automatic bank tracks the load. Current harmonics (THD-I) rise at low load;
    voltage harmonics (THD-V) are THD-I through the network impedance. Unbalance follows single-phase loads; dips are
    rare, more frequent at industrial shift starts.
  - An event in an interval: power factor < 0.92 under real load (penalty zone), THD-V > 8 %, unbalance > 2 %, or a dip.
    Label `pq_event_next_2h`: any event in this site's next four intervals.

Run: `python scripts/generate_power_quality_audit.py`
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

OUT_PATH = Path(__file__).resolve().parent.parent / "scenarios/power_quality_audit/sample_data/power_quality_audit.csv"
SEED = 2010
N_SITES = 24
INTERVAL_MIN = 30
DAYS = 7
HORIZON = 4  # intervals ahead = 2 hours

# type -> (weight, non-linear share range, motor share range, contracted kW range)
SITE_TYPES = {
    "office": (0.22, (0.45, 0.70), (0.20, 0.35), (150, 600)),
    "hospital": (0.12, (0.35, 0.55), (0.25, 0.40), (600, 2000)),
    "school": (0.16, (0.30, 0.50), (0.10, 0.25), (80, 300)),
    "hotel": (0.16, (0.25, 0.45), (0.30, 0.45), (200, 800)),
    "light_industry": (0.18, (0.30, 0.70), (0.40, 0.70), (300, 1500)),
    "shopping_centre": (0.16, (0.40, 0.65), (0.30, 0.45), (400, 1600)),
}


def _occupancy(site_type: str, hour: float, weekend: bool) -> float:
    """0..1 share of the site's peak activity at this time."""
    def window(start: float, end: float, ramp: float = 1.0) -> float:
        if hour < start - ramp or hour > end + ramp:
            return 0.0
        if hour < start:
            return (hour - (start - ramp)) / ramp
        if hour > end:
            return ((end + ramp) - hour) / ramp
        return 1.0

    if site_type == "office":
        return 0.0 if weekend else window(8, 19)
    if site_type == "school":
        return 0.0 if weekend else window(8.5, 17)
    if site_type == "hospital":
        return 0.65 + 0.35 * window(8, 20, 2)
    if site_type == "hotel":
        return 0.35 + 0.4 * window(7, 10, 1) + 0.5 * window(19, 23, 1)
    if site_type == "light_industry":
        return 0.1 if weekend else 0.15 + 0.85 * window(6, 22, 0.5)
    return 0.05 + 0.95 * window(10, 22, 1)  # shopping centre, every day


def _site_week(rng: np.random.Generator, site: int, start: pd.Timestamp) -> list[dict]:
    types = list(SITE_TYPES)
    site_type = str(rng.choice(types, p=[SITE_TYPES[t][0] for t in types]))
    _, nl_range, motor_range, kw_range = SITE_TYPES[site_type]
    nonlinear = rng.uniform(*nl_range)
    motor = rng.uniform(*motor_range)
    contracted_kw = round(float(rng.uniform(*kw_range)), -1)
    impedance = rng.uniform(0.07, 0.22)  # how strongly current harmonics become voltage harmonics here
    bank = str(rng.choice(["none", "fixed", "automatic"], p=[0.40, 0.30, 0.30]))
    single_phase = rng.uniform(0.05, 0.55)  # share of badly spread single-phase loads
    base_unbalance = rng.uniform(0.3, 1.1)
    temp_offset = rng.normal(0, 2.5)  # climate of the site's town

    rows: list[dict] = []
    n = DAYS * 24 * 60 // INTERVAL_MIN
    for i in range(n):
        ts = start + pd.Timedelta(minutes=INTERVAL_MIN * i)
        hour = ts.hour + ts.minute / 60
        weekend = ts.dayofweek >= 5
        outdoor = 17 + temp_offset + 7 * np.sin(2 * np.pi * (hour - 9) / 24) + rng.normal(0, 0.8)
        occ = _occupancy(site_type, hour, weekend)
        hvac_on = bool(occ > 0.2 and (outdoor > 24 or outdoor < 14))
        load_frac = float(np.clip(0.08 + 0.72 * occ + 0.15 * hvac_on + rng.normal(0, 0.04), 0.04, 1.05))

        motor_now = motor * (1.25 if hvac_on else 0.85)
        if bank == "automatic":
            pf = 0.975 + rng.normal(0, 0.008)
        elif bank == "fixed":
            # sized for the average load: lagging at peaks, over-compensated (leading) at night
            pf = 0.97 - 0.10 * max(0.0, load_frac - 0.75) - 0.25 * max(0.0, 0.30 - load_frac) + rng.normal(0, 0.01)
        else:
            pf = 0.985 - 0.17 * motor_now * (0.6 + 0.4 * load_frac) + rng.normal(0, 0.012)
        pf = float(np.clip(pf, 0.6, 1.0))

        thd_i = nonlinear * 32 * (1.25 - 0.5 * load_frac) + rng.normal(0, 1.2)
        resonance = 1.0 + 2.2 * max(0.0, nonlinear - 0.4) / 0.3 if bank == "fixed" else 1.0
        thd_v = 0.7 + thd_i * impedance * (0.35 + 0.65 * load_frac) * resonance + rng.normal(0, 0.25)
        unbalance = base_unbalance + single_phase * 3.2 * (1 - 0.6 * load_frac) * (occ > 0.1) + abs(rng.normal(0, 0.15))
        shift_start = site_type == "light_industry" and not weekend and abs(hour - 6) < 0.6
        dip = bool(rng.random() < (0.03 if shift_start else 0.0015))

        event = int((pf < 0.92 and load_frac > 0.3) or thd_v > 8 or unbalance > 2 or dip)
        rows.append(
            {
                "site_id": f"S{site:02d}",
                "ts": ts.strftime("%Y-%m-%d %H:%M"),
                "site_type": site_type,
                "hour": hour,
                "day_type": "weekend" if weekend else "weekday",
                "load_pct_contracted": round(100 * load_frac, 1),
                "power_factor": round(pf, 3),
                "thd_i_pct": round(float(np.clip(thd_i, 1, 60)), 2),
                "thd_v_pct": round(float(np.clip(thd_v, 0.3, 15)), 2),
                "voltage_unbalance_pct": round(float(np.clip(unbalance, 0.1, 5)), 2),
                "nonlinear_load_share_pct": round(100 * nonlinear, 1),
                "motor_load_share_pct": round(100 * motor, 1),
                "capacitor_bank": bank,
                "hvac_on": "yes" if hvac_on else "no",
                "outdoor_temp_c": round(float(outdoor), 1),
                # audit-only: what happened in this interval
                "contracted_kw": contracted_kw,
                "event_now": event,
            }
        )
    return rows


def main() -> None:
    rng = np.random.default_rng(SEED)
    start = pd.Timestamp("2025-06-02 00:00")  # a Monday
    frames = []
    for site in range(1, N_SITES + 1):
        df = pd.DataFrame(_site_week(rng, site, start))
        ahead = sum(df["event_now"].shift(-k, fill_value=0) for k in range(1, HORIZON + 1))
        df["pq_event_next_2h"] = (ahead > 0).astype(int)
        frames.append(df.iloc[:-HORIZON])
    out = pd.concat(frames, ignore_index=True)
    out.insert(0, "interval_id", [f"I{i:05d}" for i in range(1, len(out) + 1)])

    rate = out["pq_event_next_2h"].mean()
    assert 0.10 <= rate <= 0.35, f"positive rate {rate:.3f} outside the intended band"
    flagged_sites = out.groupby("site_id")["event_now"].mean()
    assert (flagged_sites < 0.02).sum() >= 4, "every site has events: no clean installation to contrast with"

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(OUT_PATH, index=False)
    print(f"wrote {len(out)} intervals to {OUT_PATH}")
    print(f"pq_event_next_2h rate: {rate:.3f}")
    print(out.groupby(["site_type", "capacitor_bank"])["event_now"].mean().round(3).to_string())
    print(out.describe(percentiles=[0.01, 0.5, 0.99]).T.round(2).to_string())


if __name__ == "__main__":
    main()
