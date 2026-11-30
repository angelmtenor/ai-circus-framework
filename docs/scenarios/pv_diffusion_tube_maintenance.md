# Diffusion Tube Maintenance (PV cells) — `pv_diffusion_tube_maintenance`

> **From the field.** Inspired by the experience of the framework's author, **Ángel Martínez Tenor**, as process
> engineer in low-pressure phosphorus tube diffusion and statistical process control at a photovoltaic cell
> manufacturer (2005-2008). Anonymised and fully synthetic: *Helios Cell Works* is fictional, and no company, person,
> machine, recipe, parameter sheet or measurement from that work is used.

## The decision

A phosphorus (POCl3) diffusion tube wears slowly: deposits build up on the quartz, mass-flow controllers and heater
zones drift, the dopant bubbler runs low, the exhaust weakens. The sheet resistance often stays inside its window
while the emitter becomes uneven — wider spread across the four boats, a growing source-to-door gradient — and the
cells then fail **later**, at antireflective coating, firing or edge isolation.

The question is the tube's, not the wafer's: **stop this tube now for preventive / predictive maintenance, before its
next loads make the following process step fail?** Stopping too late costs scrap and reprocessing; stopping too early
costs furnace hours.

## Models

| Model | Task | Target |
|---|---|---|
| `main` | classification (LightGBM + SHAP) | `maintenance_needed`: within the tube's next 3 runs, a run leaves the 45-68 Ω/□ window (or a boat leaves 41-72 Ω/□) or its downstream step fails |
| `downstream_loss` | regression (LightGBM + SHAP) | `downstream_loss_pct`: share of this run's cells the following steps will lose |

Inputs: process time since quartz cleaning, runs since saturation, hours since dopant refill, sheet-resistance SPC over
the last runs (mean, spread across boats, slope), source-to-door gradient, within-wafer non-uniformity, carrier N2 and
O2 flow deviation, dopant bath and worst heater-zone deviation, alarms in the last 24 h, room temperature, exhaust.
Outcomes known only after a run (`rs_run_mean`, `out_of_spec`, `downstream_fail`) are audit columns, never inputs.

## Tabs

- **Overview** — the story, the flow and the *From the field* note.
- **Live furnace** (`live_plant`) — six tubes ageing three loads per tick, scored by the deployed model; stop, service
  (resets the time since cleaning) or replace, all client-side.
- **Downstream loss** — what the next steps lose if the tube keeps running.

## Data

`scripts/generate_pv_diffusion_tube_maintenance.py` (seed 2006): 12 tubes × ~750 runs = 8,964 rows. Wear grows with
process time since cleaning at a tube-specific rate; history follows a calendar cleaning plus a corrective stop after
two out-of-spec runs. About 18 % of runs precede a failure within three loads, and most downstream failures happen
while the sheet resistance is still in range — the case a calendar or a fixed SPC limit misses.

## Memory

None added: one `scenario.yaml`, one CSV (~1.5 MB) and the existing `prediction` / `assistant` pods, whose model and
dataset caches are bounded by design. ETL and training run as the usual short-lived Jobs of `make k3s-pipeline`.
