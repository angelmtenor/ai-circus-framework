# Power Quality Audit — `power_quality_audit`

> **From the field.** Inspired by the experience of the framework's author, **Ángel Martínez Tenor**, as R&D and
> quality manager at an energy-efficiency engineering firm (2010-2011), where energy audits included power-quality
> analysis of more than fifty installations, each logged continuously for at least a week. Anonymised and fully
> synthetic: *Watt Audit Engineering* and its 24 client sites are fictional, and no company, client, meter or
> measurement from that work is used.

## The decision

An energy audit logs each building's electrical network for a week. Problems come and go with the hours, the weather
and how the site is compensated: a hotel without a capacitor bank pays reactive penalties when its HVAC runs; an
industrial site with a fixed bank and many variable-speed drives resonates, and its voltage harmonics climb; badly
spread single-phase loads unbalance the phases at night. A report that reads only weekly averages misses them.

The question, interval by interval: **will this installation have a power-quality event in the next two hours?**
Over the week, the sites that keep flagging are the ones that need a fix — a capacitor bank, automatic steps instead of
a fixed bank, a detuned / harmonic filter, or a load rebalance.

## Model

| Model | Task | Target |
|---|---|---|
| `main` | classification (LightGBM + SHAP) | `pq_event_next_2h`: within the next four 30-minute intervals, a power factor under 0.92 under real load (reactive-penalty zone), voltage THD over 8 %, voltage unbalance over 2 %, or a voltage dip |

Inputs: site type, hour, weekday/weekend, load as a share of contracted power, power factor, current and voltage THD,
voltage unbalance, non-linear and motor load shares, capacitor bank (none / fixed / automatic), HVAC running, outdoor
temperature. The interval's own outcome (`event_now`) and the contract size are audit columns, never inputs.

## Tabs

- **Overview** — the story, the flow and the *From the field* note.
- **Audit campaign** (`fleet_health`) — twelve sites' logged weeks replayed 30 minutes at a time, each scored by the
  deployed model (green / amber / red at 0.3 and 0.6).

## Data

`scripts/generate_power_quality_audit.py` (seed 2010): 24 sites × one week × 30 minutes = 7,968 intervals. Event mix:
reactive about 9 % of intervals, unbalance about 5 %, voltage harmonics about 3 %, dips rare; about a quarter of the
intervals precede an event within two hours. Compensated offices and schools stay almost clean; uncompensated hotels,
light industry and shopping centres, and fixed banks on drive-heavy sites, do not.

## Memory

None added: one `scenario.yaml`, one CSV (~1 MB), the existing `prediction` / `assistant` pods and the usual
short-lived Jobs of `make k3s-pipeline`.
