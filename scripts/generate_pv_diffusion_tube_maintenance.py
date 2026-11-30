#!/usr/bin/env python3
"""Synthetic data generator for the `pv_diffusion_tube_maintenance` scenario.

Produces `scenarios/pv_diffusion_tube_maintenance/sample_data/pv_diffusion_tube_maintenance.csv`: one row per
diffusion run of a low-pressure phosphorus (POCl3) diffusion tube at **Helios Cell Works**, a fictional
photovoltaic cell manufacturer. The decision it supports is the tube's, not the wafer's: *stop this tube now for
preventive / predictive maintenance, before its next loads make the following process step fail?*

Inspired by the field experience of the framework's author, Ángel Martínez Tenor, as process engineer in tube
diffusion and SPC at a photovoltaic cell manufacturer (2005-2008). Anonymised and fully synthetic: no company,
person, machine, recipe, parameter sheet or measurement from that work is used; every range below is textbook
physics or a round illustrative number.

Model (per tube, run by run):
  - A latent **wear** `c` grows with process time since the last quartz cleaning (deposits, contamination,
    depleted tube walls), at a tube-specific rate. Gas mass-flow controllers drift (a signed random walk), heater
    zones drift away from their setpoints, the dopant bath runs hot as the bubbler empties between refills, and the
    exhaust degrades in short episodes. Maintenance resets the wear and, sometimes, recalibrates the flows/zones.
  - Each run's sheet resistance follows dose x diffusivity: wear, low carrier/O2 flow, a hot/low bath and a warm room
    push it up; its spread across the four boats, the source-to-door gradient and the within-wafer non-uniformity
    widen with wear, heater drift and a poor exhaust - *before* the mean leaves its window.
  - The **next process** (antireflective coating, firing, edge isolation) fails with a probability that rises with
    wear, gradient and spread, so it can fail while the sheet resistance is still "green": the interesting case.
  - Label `maintenance_needed`: within this tube's **next 3 runs**, a run is out of its sheet-resistance window or
    its downstream step fails. A business-defined target, not a raw alarm.
  - History follows a realistic policy: calendar cleaning every few hundred runs, plus a corrective cleaning after
    two consecutive out-of-spec runs. Outcome columns (`out_of_spec`, `downstream_fail`, `rs_run_mean`) are
    audit-only and excluded from the model.

Run: `python scripts/generate_pv_diffusion_tube_maintenance.py`
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

OUT_PATH = (
    Path(__file__).resolve().parent.parent
    / "scenarios/pv_diffusion_tube_maintenance/sample_data/pv_diffusion_tube_maintenance.csv"
)
SEED = 2006
N_TUBES = 12
RUNS_PER_TUBE = 750
RUN_MINUTES = 75  # one load: heat-up, pre-deposition, drive-in, cool-down
HORIZON_RUNS = 3  # the label looks this many runs ahead

RS_NOMINAL = 55.0  # ohm/sq, a typical industrial screen-printed emitter
RS_WINDOW = (45.0, 68.0)  # the run mean must stay inside
RS_BOAT_LIMITS = (41.0, 72.0)  # and no boat may fall outside these


def _sigmoid(x: float) -> float:
    return 1.0 / (1.0 + np.exp(-x))


def _tube_history(rng: np.random.Generator, tube: int, start: pd.Timestamp) -> list[dict]:
    life_runs = rng.uniform(170, 250)  # runs to full wear without cleaning (tube-specific)
    calendar_every = rng.uniform(230, 380)  # the plant's preventive cleaning interval for this tube

    runs_since_clean = int(rng.integers(0, 120))
    runs_since_sat = int(rng.integers(0, 30))
    sat_every = rng.uniform(25, 40)
    hours_since_refill = rng.uniform(0, 300)
    refill_every = rng.uniform(280, 400)
    n2_dev = rng.normal(0, 1.0)  # signed %, carrier N2 through the bubbler
    o2_dev = rng.normal(0, 1.0)
    zone_dev = abs(rng.normal(0.5, 0.4))  # degC, worst heater zone vs setpoint
    exhaust_bad = False
    consecutive_oos = 0
    ts = start + pd.Timedelta(minutes=int(rng.integers(0, 600)))

    rows: list[dict] = []
    recent_rs: list[float] = []
    recent_spread: list[float] = []
    for _ in range(RUNS_PER_TUBE):
        # --- equipment state drifts ---------------------------------------------------------------
        n2_dev = float(np.clip(0.985 * n2_dev + rng.normal(0, 0.35), -15, 15))
        o2_dev = float(np.clip(0.985 * o2_dev + rng.normal(0, 0.3), -15, 15))
        zone_dev = float(np.clip(zone_dev + 0.006 + rng.normal(0, 0.05), 0, 8))
        exhaust_bad = (rng.random() > 0.06) if exhaust_bad else (rng.random() < 0.004)
        hours_since_refill += RUN_MINUTES / 60 + rng.uniform(0, 0.6)
        if hours_since_refill > refill_every:
            hours_since_refill, refill_every = rng.uniform(0, 3), rng.uniform(280, 400)
        bath_dev = 0.1 + max(0.0, (hours_since_refill - 300) / 100) * 1.2 + abs(rng.normal(0, 0.12))
        day = ts.dayofyear + ts.hour / 24
        room = float(np.clip(24 + 1.4 * np.sin(2 * np.pi * day / 365) + 0.6 * np.sin(2 * np.pi * ts.hour / 24)
                             + rng.normal(0, 0.5), 21, 30))

        wear = (runs_since_clean / life_runs) ** 2

        # --- this run's diffusion ------------------------------------------------------------------
        log_rs = (
            np.log(RS_NOMINAL)
            + 0.20 * wear
            + 0.006 * max(0, runs_since_sat - 28)
            - 0.012 * n2_dev
            - 0.006 * o2_dev
            + 0.07 * bath_dev
            + 0.015 * (room - 25)
            + rng.normal(0, 0.025)
        )
        rs = float(np.exp(log_rs))
        spread = 0.8 + 7 * wear + 0.35 * zone_dev + 1.2 * exhaust_bad + abs(rng.normal(0, 0.4))
        gradient = 2 + 12 * wear + 3 * exhaust_bad + 0.4 * zone_dev + abs(rng.normal(0, 0.8))
        uniformity = 3 + 7 * wear + 0.3 * zone_dev + abs(rng.normal(0, 0.7))
        alarms = int(rng.poisson(0.15 + 0.12 * abs(n2_dev) + 0.08 * abs(o2_dev) + 1.2 * exhaust_bad))

        out_of_spec = int(
            not (RS_WINDOW[0] <= rs <= RS_WINDOW[1]) or rs + spread > RS_BOAT_LIMITS[1] or rs - spread < RS_BOAT_LIMITS[0]
        )
        p_fail = _sigmoid(-7.0 + 4.6 * wear + 0.12 * gradient + 0.18 * spread + 0.2 * zone_dev + 0.8 * exhaust_bad)
        downstream_fail = int(rng.random() < p_fail)
        loss = float(np.clip(1 + 10 * wear**2 + 0.35 * gradient + 0.4 * spread + 6 * downstream_fail
                             + rng.normal(0, 0.8), 0, 45))

        recent_rs = (recent_rs + [rs])[-10:]
        recent_spread = (recent_spread + [spread])[-5:]
        slope = float(np.polyfit(np.arange(len(recent_rs)), recent_rs, 1)[0]) if len(recent_rs) >= 3 else 0.0

        rows.append(
            {
                "tube_id": f"T{tube:02d}",
                "run_ts": ts.strftime("%Y-%m-%d %H:%M"),
                "process_min_since_cleaning": runs_since_clean * RUN_MINUTES,
                "runs_since_saturation": runs_since_sat,
                "hours_since_dopant_refill": round(hours_since_refill, 1),
                "rs_mean_last5": round(float(np.mean(recent_rs[-5:])), 2),
                "rs_spread_last5": round(float(np.mean(recent_spread)), 2),
                "rs_slope_last10": round(slope, 3),
                "source_door_gradient_pct": round(gradient, 2),
                "uniformity_pct": round(uniformity, 2),
                "n2_carrier_mfc_dev_pct": round(abs(n2_dev), 2),
                "o2_mfc_dev_pct": round(abs(o2_dev), 2),
                "dopant_bath_dev_c": round(bath_dev, 2),
                "zone_temp_dev_c": round(zone_dev, 2),
                "alarms_last_24h": alarms,
                "room_temp_c": round(room, 1),
                "exhaust_status": "degraded" if exhaust_bad else "ok",
                # audit-only outcomes (excluded from the model)
                "rs_run_mean": round(rs, 2),
                "out_of_spec": out_of_spec,
                "downstream_fail": downstream_fail,
                "downstream_loss_pct": round(loss, 2),
            }
        )

        # --- what the plant did after this run -----------------------------------------------------
        consecutive_oos = consecutive_oos + 1 if out_of_spec else 0
        ts += pd.Timedelta(minutes=RUN_MINUTES + int(rng.integers(5, 40)))
        runs_since_clean += 1
        runs_since_sat += 1
        if runs_since_sat > sat_every:
            runs_since_sat, sat_every = 0, rng.uniform(25, 40)
        if consecutive_oos >= 2 or runs_since_clean > calendar_every:
            runs_since_clean, runs_since_sat, consecutive_oos = 0, 0, 0
            calendar_every = rng.uniform(230, 380)
            n2_dev, o2_dev = rng.normal(0, 0.5), rng.normal(0, 0.5)  # flows are always re-checked at a stop
            if rng.random() < 0.3:
                zone_dev = abs(rng.normal(0.4, 0.3))
            exhaust_bad = False
            ts += pd.Timedelta(hours=int(rng.integers(6, 14)))  # the stop itself
    return rows


def main() -> None:
    rng = np.random.default_rng(SEED)
    start = pd.Timestamp("2025-01-06 06:00")
    frames = []
    for tube in range(1, N_TUBES + 1):
        df = pd.DataFrame(_tube_history(rng, tube, start))
        event = ((df["out_of_spec"] == 1) | (df["downstream_fail"] == 1)).astype(int)
        ahead = sum(event.shift(-k, fill_value=0) for k in range(1, HORIZON_RUNS + 1))
        df["maintenance_needed"] = (ahead > 0).astype(int)
        frames.append(df.iloc[:-HORIZON_RUNS])  # the last runs have no full horizon
    out = pd.concat(frames, ignore_index=True)
    out.insert(0, "run_id", [f"R{i:05d}" for i in range(1, len(out) + 1)])

    positive_rate = out["maintenance_needed"].mean()
    assert 0.08 <= positive_rate <= 0.30, f"positive rate {positive_rate:.3f} outside the intended band"
    assert out["process_min_since_cleaning"].max() > 15000, "no tube ever ran long enough to wear"

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(OUT_PATH, index=False)
    print(f"wrote {len(out)} runs to {OUT_PATH}")
    print(f"maintenance_needed rate: {positive_rate:.3f}")
    print(f"out_of_spec rate: {out['out_of_spec'].mean():.3f}  downstream_fail rate: {out['downstream_fail'].mean():.3f}")
    print(out.describe(percentiles=[0.01, 0.5, 0.99]).T.round(2).to_string())


if __name__ == "__main__":
    main()
