# Diffusion Tube Maintenance (PV cells) — `pv_diffusion_tube_maintenance` - Data

Source: docs/scenarios/pv_diffusion_tube_maintenance.md (this repository)

`scripts/generate_pv_diffusion_tube_maintenance.py` (seed 2006): 12 tubes × ~750 runs = 8,964 rows. Wear grows with
process time since cleaning at a tube-specific rate; history follows a calendar cleaning plus a corrective stop after
two out-of-spec runs. About 18 % of runs precede a failure within three loads, and most downstream failures happen
while the sheet resistance is still in range — the case a calendar or a fixed SPC limit misses.
