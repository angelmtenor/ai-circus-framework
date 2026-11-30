# Diffusion Tube Maintenance (PV cells) — `pv_diffusion_tube_maintenance` - Models

Source: docs/scenarios/pv_diffusion_tube_maintenance.md (this repository)

| Model | Task | Target |
|---|---|---|
| `main` | classification (LightGBM + SHAP) | `maintenance_needed`: within the tube's next 3 runs, a run leaves the 45-68 Ω/□ window (or a boat leaves 41-72 Ω/□) or its downstream step fails |
| `downstream_loss` | regression (LightGBM + SHAP) | `downstream_loss_pct`: share of this run's cells the following steps will lose |

Inputs: process time since quartz cleaning, runs since saturation, hours since dopant refill, sheet-resistance SPC over
the last runs (mean, spread across boats, slope), source-to-door gradient, within-wafer non-uniformity, carrier N2 and
O2 flow deviation, dopant bath and worst heater-zone deviation, alarms in the last 24 h, room temperature, exhaust.
Outcomes known only after a run (`rs_run_mean`, `out_of_spec`, `downstream_fail`) are audit columns, never inputs.
