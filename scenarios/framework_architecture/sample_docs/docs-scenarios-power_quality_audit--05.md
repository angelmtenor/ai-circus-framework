# Power Quality Audit — `power_quality_audit` - Data

Source: docs/scenarios/power_quality_audit.md (this repository)

`scripts/generate_power_quality_audit.py` (seed 2010): 24 sites × one week × 30 minutes = 7,968 intervals. Event mix:
reactive about 9 % of intervals, unbalance about 5 %, voltage harmonics about 3 %, dips rare; about a quarter of the
intervals precede an event within two hours. Compensated offices and schools stay almost clean; uncompensated hotels,
light industry and shopping centres, and fixed banks on drive-heavy sites, do not.
