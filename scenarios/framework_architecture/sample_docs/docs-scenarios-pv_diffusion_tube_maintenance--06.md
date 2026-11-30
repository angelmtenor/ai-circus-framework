# Diffusion Tube Maintenance (PV cells) — `pv_diffusion_tube_maintenance` - Memory

Source: docs/scenarios/pv_diffusion_tube_maintenance.md (this repository)

None added: one `scenario.yaml`, one CSV (~1.5 MB) and the existing `prediction` / `assistant` pods, whose model and
dataset caches are bounded by design. ETL and training run as the usual short-lived Jobs of `make k3s-pipeline`.
