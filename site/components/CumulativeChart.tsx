import { netReturns, type Card } from "@/lib/contract";
import { fixed, percent } from "@/lib/format";
import { runningTotal, ticks, yearEnds } from "@/lib/series";
import { COSTS_EXCLUDED } from "@/lib/words";

interface Series {
  first_month: number;
  gross: number[];
  net: number[] | null;
}

function Plot({ card, series, width, className }: { card: Card; series: Series; width: number; className: string }) {
  const height = 400;
  const box = { left: 52, right: width - 66, top: 66, bottom: height - 26 };
  const gross = runningTotal(series.gross);
  const net = series.net && runningTotal(series.net);
  const values = [...gross, ...(net ?? [])];
  const low = Math.min(0, ...values);
  const marks = ticks(low, Math.max(...values)).filter((v) => v >= low);
  const high = marks.at(-1)!;
  const n = gross.length;
  const x = (monthsPassed: number) => box.left + (monthsPassed / n) * (box.right - box.left);
  const y = (v: number) => box.bottom - ((v - low) / (high - low)) * (box.bottom - box.top);
  const path = (totals: number[]) =>
    `M${box.left} ${y(0).toFixed(1)}${totals.map((v, i) => `L${x(i + 1).toFixed(1)} ${y(v).toFixed(1)}`).join("")}`;

  const { own, gap, post } = card.windows;
  const sampleEnd = x(own.months);
  const published = x(own.months + gap.months);
  const firstYear = Math.floor(series.first_month / 100);
  const offset = (series.first_month % 100) - 1; // months of the first year that are missing
  const yearX = (year: number) => x((year - firstYear) * 12 - offset);
  const step = n / 12 / (width / 90) > 10 ? 20 : n / 12 / (width / 90) > 5 ? 10 : 5;
  const yearTicks: number[] = [];
  for (let year = Math.ceil(firstYear / step) * step; yearX(year) <= box.right; year += step) if (yearX(year) >= box.left) yearTicks.push(year);

  // The end labels keep 28 units between them (two lines of text each).
  let grossY = y(gross[n - 1]);
  let netY = net ? y(net[n - 1]) : 0;
  if (net && Math.abs(grossY - netY) < 30) {
    const middle = Math.min(box.bottom - 30, Math.max(box.top + 15, (grossY + netY) / 2));
    const up = gross[n - 1] >= net[n - 1] ? 1 : -1;
    [grossY, netY] = [middle - 15 * up, middle + 15 * up];
  }

  /** A label above the plot, kept inside the picture. */
  const note = (at: number, row: number, words: string, strong = false) => {
    const length = words.length * 6.6;
    const flip = at + length > width;
    return (
      <text x={flip ? Math.max(at - 6, length) : at + 6} y={12 + row * 17} textAnchor={flip ? "end" : "start"} className={strong ? "strong" : undefined}>
        {words}
      </text>
    );
  };

  return (
    <svg className={`chart ${className}`} viewBox={`0 0 ${width} ${height}`} aria-hidden="true">
      {card.fake && (
        <text className={`watermark ${className === "narrow" ? "slim" : ""}`} x={(box.left + box.right) / 2} y={(box.top + box.bottom) / 2} textAnchor="middle">
          DEMO DATA
        </text>
      )}
      {marks.map((v) => (
        <g key={v}>
          <path className={v === 0 ? "zero" : "grid"} d={`M${box.left} ${y(v)}H${box.right}`} />
          <text x={box.left - 7} y={y(v) + 4} textAnchor="end">
            {percent(v, 0)}
          </text>
        </g>
      ))}
      {yearTicks.map((year) => (
        <text key={year} x={yearX(year)} y={height - 6} textAnchor="middle">
          {year}
        </text>
      ))}
      {note(box.left - 6, 0, "The paper's own years")}
      {own.months > 0 && gap.months > 0 && (
        <>
          <path className="sample-end" d={`M${sampleEnd} ${19}V${box.bottom}`} />
          {note(sampleEnd, 1, `Gap, sample ended ${own.last_year}`)}
        </>
      )}
      <path className="published" d={`M${published} ${36}V${box.bottom}`} />
      {note(published, 2, `After publication in ${card.year}`, true)}
      <path className="gross" d={path(gross)} />
      {net && <path className="net" d={path(net)} />}
      <text x={box.right + 6} y={grossY}>
        <tspan x={box.right + 6} className="strong">{percent(gross[n - 1], 0)}</tspan>
        <tspan x={box.right + 6} dy="13">before</tspan>
      </text>
      {net && (
        <text x={box.right + 6} y={netY}>
          <tspan x={box.right + 6} className="strong">{percent(net[n - 1], 0)}</tspan>
          <tspan x={box.right + 6} dy="13">after</tspan>
        </text>
      )}
      {yearEnds(series.first_month, series.gross, series.net).map((end) => {
        const from = Math.max(box.left, yearX(end.year));
        return (
          <rect key={end.year} className="hit" x={from.toFixed(1)} y={box.top} width={Math.max(0, Math.min(box.right, yearX(end.year + 1)) - from).toFixed(1)} height={box.bottom - box.top}>
            <title>{`End of ${end.year}: ${percent(end.gross, 0)} before costs${end.net === null ? "" : `, ${percent(end.net, 0)} after costs`}`}</title>
          </rect>
        );
      })}
    </svg>
  );
}

export function CumulativeChart({ card }: { card: Card }) {
  const { windows } = card;
  if (!card.series)
    return (
      <section className="sheet">
        <h2>Running total of monthly returns</h2>
        <p>{card.series_note}</p>
      </section>
    );
  const series: Series = { first_month: card.series.first_month, gross: card.series.gross, net: netReturns(card.series) };
  const ends = yearEnds(series.first_month, series.gross, series.net);
  const at = (year: number | null) => ends.find((e) => e.year === year);
  const say = (when: string, e: (typeof ends)[number] | undefined) =>
    e && `${when} (${e.year}) it stood at ${percent(e.gross, 0)} before costs${e.net === null ? "" : ` and ${percent(e.net, 0)} after costs`}.`;
  return (
    <figure className="sheet" style={{ margin: 0 }}>
      <header>
        <h2>Running total of monthly returns</h2>
        <p className="small">
          Each month&apos;s return is added to the last, not compounded, so a steady strategy draws a straight line and a
          fading one bends toward flat. The red line marks the end of the publication year.{" "}
          {series.net && "Costs are known per year, so each month of a year is charged the same."}
        </p>
      </header>
      <ul className="legend">
        <li>
          <svg viewBox="0 0 28 14" className="chart" aria-hidden="true"><path className="gross" d="M0 7H28" /></svg>
          Before costs (thin line)
        </li>
        {series.net && (
          <li>
            <svg viewBox="0 0 28 14" className="chart" aria-hidden="true"><path className="net" d="M0 7H28" style={{ strokeWidth: 3.5 }} /></svg>
            After costs (thick line)
          </li>
        )}
      </ul>
      <Plot card={card} series={series} width={690} className="wide" />
      <Plot card={card} series={series} width={320} className="narrow" />
      <p className="hidden">
        Chart summary. {say("At the end of the paper's own years", at(windows.own.last_year))}{" "}
        {say("At the end of the publication year", at(windows.gap.last_year))}{" "}
        {say("At the end of the data", ends.at(-1))} The table below gives every year.
      </p>
      <figcaption className="small">{series.net ? COSTS_EXCLUDED : "This strategy has no series after costs."}</figcaption>
      <details>
        <summary>Year by year as a table</summary>
        <div className="scroll" role="region" aria-label="Running total by year" tabIndex={0}>
          <table>
            <thead>
              <tr>
                <th scope="col">End of</th>
                <th scope="col" className="num">Before costs</th>
                {series.net && <th scope="col" className="num">After costs</th>}
              </tr>
            </thead>
            <tbody>
              {ends.map((e) => (
                <tr key={e.year}>
                  <th scope="row">{e.year}</th>
                  <td className="num">{fixed(e.gross * 100, 1)}%</td>
                  {e.net !== null && <td className="num">{fixed(e.net * 100, 1)}%</td>}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </figure>
  );
}
