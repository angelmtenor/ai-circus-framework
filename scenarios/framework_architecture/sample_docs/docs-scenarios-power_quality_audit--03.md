# Power Quality Audit — `power_quality_audit` - Model

Source: docs/scenarios/power_quality_audit.md (this repository)

| Model | Task | Target |
|---|---|---|
| `main` | classification (LightGBM + SHAP) | `pq_event_next_2h`: within the next four 30-minute intervals, a power factor under 0.92 under real load (reactive-penalty zone), voltage THD over 8 %, voltage unbalance over 2 %, or a voltage dip |

Inputs: site type, hour, weekday/weekend, load as a share of contracted power, power factor, current and voltage THD,
voltage unbalance, non-linear and motor load shares, capacitor bank (none / fixed / automatic), HVAC running, outdoor
temperature. The interval's own outcome (`event_now`) and the contract size are audit columns, never inputs.
