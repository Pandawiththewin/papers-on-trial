import { WINDOWS, type Interval, type Pooled, type PooledMarket } from "@/lib/contract";
import { NONE, percent } from "@/lib/format";
import { ticks } from "@/lib/series";
import { COSTS_EXCLUDED, WINDOW_LABEL } from "@/lib/words";

const SHORT = { own: ["The paper's", "own years"], gap: ["Gap up to", "publication"], post: ["After", "publication"] };

/** The whole-market papers have no researched costs, so there is nothing after costs to draw. */
type Shown = Pooled | (PooledMarket & { net: null });

function Plot({ pooled, fake, width, className }: { pooled: Shown; fake: boolean; width: number; className: string }) {
  const height = 330;
  const box = { left: 46, right: width - 6, top: 18, bottom: height - 44 };
  const all = [pooled.gross, ...(pooled.net ? [pooled.net] : [])].flatMap((row) => WINDOWS.flatMap((w) => (row[w] ? [row[w].low, row[w].high] : [])));
  const marks = ticks(Math.min(...all), Math.max(...all));
  const [low, high] = [marks[0], marks.at(-1)!];
  const y = (v: number) => box.bottom - ((v - low) / (high - low)) * (box.bottom - box.top);
  const band = (box.right - box.left) / 3;
  const series = [
    { row: pooled.gross, name: "gross", shift: pooled.net ? -band * 0.2 : 0 },
    ...(pooled.net ? [{ row: pooled.net, name: "net", shift: band * 0.2 }] : []),
  ];
  return (
    <svg className={`chart ${className}`} viewBox={`0 0 ${width} ${height}`} aria-hidden="true">
      {fake && (
        <text className={`watermark ${className === "narrow" ? "slim" : ""}`} x={(box.left + box.right) / 2} y={height / 2} textAnchor="middle">
          DEMO DATA
        </text>
      )}
      {marks.map((v) => (
        <g key={v}>
          <path className={v === 0 ? "zero" : "grid"} d={`M${box.left} ${y(v)}H${box.right}`} />
          <text x={box.left - 8} y={y(v) + 4} textAnchor="end">
            {percent(v, 1)}
          </text>
        </g>
      ))}
      <path className="published" d={`M${box.left + 2 * band} ${box.top - 12}V${box.bottom + 32}`} />
      {WINDOWS.map((w, i) => {
        const middle = box.left + band * (i + 0.5);
        return (
          <g key={w}>
            <text className="strong" textAnchor="middle" y={box.bottom + 20}>
              <tspan x={middle}>{SHORT[w][0]}</tspan>
              <tspan x={middle} dy="15">{SHORT[w][1]}</tspan>
            </text>
            {series.map(({ row, name, shift }) => {
              const value: Interval | null = row[w];
              if (value === null) return null;
              return (
                <g key={name}>
                  <title>{`${WINDOW_LABEL[w]}, ${name === "gross" ? "before" : "after"} costs: ${percent(value.mean)}, interval ${percent(value.low)} to ${percent(value.high)}`}</title>
                  <path className={`${name} whisker`} d={`M${middle + shift} ${y(value.low)}V${y(value.high)}`} />
                  <circle className={`dot-${name}`} cx={middle + shift} cy={y(value.mean)} r="6" />
                  <rect className="hit" x={middle + shift - 14} y={y(value.high) - 20} width="28" height={y(value.low) - y(value.high) + 28} />
                  <text className="strong" x={middle + shift} y={y(value.high) - 7} textAnchor="middle">
                    {percent(value.mean)}
                  </text>
                </g>
              );
            })}
          </g>
        );
      })}
    </svg>
  );
}

export function PooledChart({ pooled, fake }: { pooled: Shown; fake: boolean }) {
  const level = percent(pooled.level, 0);
  return (
    <figure className="sheet" style={{ margin: 0 }}>
      <header>
        <h2>Average monthly return, before and after publication{!pooled.net && ": whole-market strategies"}</h2>
        <p className="small">Every paper counts equally. The bar through each dot is a {level} interval, the range of averages that fit the data.</p>
      </header>
      <ul className="legend">
        <li>
          <svg viewBox="0 0 28 14" className="chart" aria-hidden="true"><path className="gross whisker" d="M0 7H28" /><circle className="dot-gross" cx="14" cy="7" r="5" /></svg>
          Before costs
        </li>
        {pooled.net && (
          <li>
            <svg viewBox="0 0 28 14" className="chart" aria-hidden="true"><path className="net whisker" d="M0 7H28" /><circle className="dot-net" cx="14" cy="7" r="6" /></svg>
            After costs
          </li>
        )}
        <li>
          <svg viewBox="0 0 28 14" className="chart" aria-hidden="true"><path className="published" d="M14 0V14" /></svg>
          Publication
        </li>
      </ul>
      <Plot pooled={pooled} fake={fake} width={540} className="wide" />
      <Plot pooled={pooled} fake={fake} width={320} className="narrow" />
      <figcaption className="small">
        {!pooled.net && (
          <>
            Averaged are {pooled.papers.own} papers in their own years, {pooled.papers.gap} in the gap and {pooled.papers.post}{" "}
            after publication, all before costs, because no researched cost exists for them. Papers that were not tested are
            left out.
          </>
        )}
        {pooled.net && <>The same papers are averaged before and after costs: {pooled.papers.own} in their own years, {pooled.papers.gap} in the
        gap and {pooled.papers.post} after publication. Papers judged before costs and
        papers without an outcome are left out. The second group includes rebuilds that missed the bar in the paper&apos;s own
        years, so the average in those years may look better than it would with them.{" "}
        {COSTS_EXCLUDED}</>}
      </figcaption>
      <details>
        <summary>The same numbers as a table</summary>
        <div className="scroll" role="region" aria-label="Pooled averages" tabIndex={0}>
          <table>
            <thead>
              <tr>
                <th scope="col">Years</th>
                <th scope="col" className="num">Papers</th>
                <th scope="col" className="num">Before costs</th>
                <th scope="col" className="num">{level} interval</th>
                {pooled.net && <th scope="col" className="num">After costs</th>}
                {pooled.net && <th scope="col" className="num">{level} interval</th>}
              </tr>
            </thead>
            <tbody>
              {WINDOWS.map((w) => (
                <tr key={w}>
                  <th scope="row">{WINDOW_LABEL[w]}</th>
                  <td className="num">{pooled.papers[w]}</td>
                  {[pooled.gross[w], ...(pooled.net ? [pooled.net[w]] : [])].map((value, i) => [
                    <td key={`${i}m`} className="num">{percent(value?.mean ?? null)}</td>,
                    <td key={`${i}i`} className="num">{value ? `${percent(value.low)} to ${percent(value.high)}` : NONE}</td>,
                  ])}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </figure>
  );
}
