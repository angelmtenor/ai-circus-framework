# Power Quality Audit — `power_quality_audit` - The decision

Source: docs/scenarios/power_quality_audit.md (this repository)

An energy audit logs each building's electrical network for a week. Problems come and go with the hours, the weather
and how the site is compensated: a hotel without a capacitor bank pays reactive penalties when its HVAC runs; an
industrial site with a fixed bank and many variable-speed drives resonates, and its voltage harmonics climb; badly
spread single-phase loads unbalance the phases at night. A report that reads only weekly averages misses them.

The question, interval by interval: **will this installation have a power-quality event in the next two hours?**
Over the week, the sites that keep flagging are the ones that need a fix — a capacitor bank, automatic steps instead of
a fixed bank, a detuned / harmonic filter, or a load rebalance.
