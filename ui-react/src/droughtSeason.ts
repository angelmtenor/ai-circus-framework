// The drought control room's "compared with other years" view: one series' weekly history folded onto the calendar
// year, so this year reads against last year, the 5- and 10-year means and the range since the history starts.
// Pure functions over the control room's weekly history (no fetching, nothing drawn here).

export type SeasonPoint = { week: number; value: number };
export type Season = {
  year: number; // the year being compared (the latest reading's)
  weeks: number; // bins on the axis: 52 (the last one also holds 30-31 Dec, so no bin is a day or two)
  current: (number | null)[]; // this year, up to the latest reading
  lastYear: (number | null)[];
  mean5: (number | null)[]; // mean of the 5 years before this one, per week
  mean10: (number | null)[];
  low: (number | null)[]; // min and max per week over every complete year before this one
  high: (number | null)[];
  firstYear: number; // the oldest year in the range
  // The same week as the latest reading: today's value next to each reference.
  today: { week: number; current: number | null; lastYear: number | null; mean5: number | null; mean10: number | null };
};

const WEEKS = 52;
const DAY_MS = 86_400_000;

/** Week of the year, 0-51: days 1-7 are week 0, so the same calendar days share a bin every year (the last bin also
 * takes 30-31 December, which would otherwise be a bin of one or two days that only some years reach). */
export function weekOfYear(iso: string): number {
  const day = Date.parse(`${iso}T00:00:00Z`);
  const jan1 = Date.UTC(Number(iso.slice(0, 4)), 0, 1);
  return Math.min(WEEKS - 1, Math.floor((day - jan1) / DAY_MS / 7));
}

/** The date a week bin starts on in `year`, for the chart's axis. */
export function weekDate(year: number, week: number): string {
  return new Date(Date.UTC(year, 0, 1) + week * 7 * DAY_MS).toISOString().slice(0, 10);
}

function mean(values: (number | null | undefined)[]): number | null {
  const real = values.filter((v): v is number => typeof v === "number" && Number.isFinite(v));
  return real.length ? real.reduce((a, b) => a + b, 0) / real.length : null;
}

/** Each year's value per week bin (the mean of the history's points that fall in it). */
export function byYear(dates: string[], values: (number | null)[]): Map<number, (number | null)[]> {
  const sums = new Map<number, { sum: number[]; n: number[] }>();
  dates.forEach((d, i) => {
    const v = values[i];
    if (typeof v !== "number" || !Number.isFinite(v)) return;
    const year = Number(d.slice(0, 4));
    const slot = sums.get(year) ?? { sum: Array(WEEKS).fill(0), n: Array(WEEKS).fill(0) };
    const w = weekOfYear(d);
    slot.sum[w] += v;
    slot.n[w] += 1;
    sums.set(year, slot);
  });
  const out = new Map<number, (number | null)[]>();
  for (const [year, { sum, n }] of sums) out.set(year, sum.map((s, w) => (n[w] ? s / n[w] : null)));
  return out;
}

/** The comparison for the latest year in the history, or null when there is no earlier year to compare with. */
export function season(dates: string[], values: (number | null)[], asOf: string): Season | null {
  const years = byYear(dates, values);
  const year = Number(asOf.slice(0, 4));
  const before = [...years.keys()].filter((y) => y < year).sort((a, b) => a - b);
  if (!before.length) return null;
  const empty: (number | null)[] = Array(WEEKS).fill(null);
  const current = years.get(year) ?? empty;
  const lastYear = years.get(year - 1) ?? empty;
  const meanOf = (span: number) =>
    Array.from({ length: WEEKS }, (_, w) => mean(before.slice(-span).map((y) => years.get(y)?.[w])));
  const mean5 = meanOf(5);
  const mean10 = meanOf(10);
  const low = Array.from({ length: WEEKS }, (_, w) => {
    const v = before.map((y) => years.get(y)?.[w]).filter((x): x is number => typeof x === "number");
    return v.length ? Math.min(...v) : null;
  });
  const high = Array.from({ length: WEEKS }, (_, w) => {
    const v = before.map((y) => years.get(y)?.[w]).filter((x): x is number => typeof x === "number");
    return v.length ? Math.max(...v) : null;
  });
  // The latest week with a reading this year: its bin is "today" on every line.
  let week = weekOfYear(asOf);
  while (week > 0 && current[week] === null) week -= 1;
  return {
    year,
    weeks: WEEKS,
    current,
    lastYear,
    mean5,
    mean10,
    low,
    high,
    firstYear: before[0],
    today: { week, current: current[week], lastYear: lastYear[week], mean5: mean5[week], mean10: mean10[week] },
  };
}

/** The week bins with a value, as the chart's dates (on the compared year's calendar) and values. */
export function seasonLine(season: Season, values: (number | null)[]): { ds: string[]; values: number[] } {
  const ds: string[] = [];
  const out: number[] = [];
  values.forEach((v, w) => {
    if (v === null) return;
    ds.push(weekDate(season.year, w));
    out.push(Math.round(v * 10) / 10);
  });
  return { ds, values: out };
}
