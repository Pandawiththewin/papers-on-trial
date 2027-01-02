import type { Block, Card } from "@/lib/contract";
import { percent, years } from "@/lib/format";
import { ticks } from "@/lib/series";

/** The average month of a block. Blocks differ in length, so their sums cannot be compared with each other. */
const average = (block: Block) => block.sum / block.months;

function Plot({ card, blocks, width, className }: { card: Card; blocks: Block[]; width: number; className: string }) {
  const height = 330;
  const box = { left: 52, right: width - 8, top: 40, bottom: height - 26 };
  const values = blocks.map(average);
  const marks = ticks(Math.min(...values), Math.max(...values));
  const [low, high] = [marks[0], marks.at(-1)!];
  const [first, end] = [blocks[0].first_year, blocks.at(-1)!.last_year + 1];
  const x = (year: number) => box.left + ((year - first) / (end - first)) * (box.right - box.left);
  const y = (v: number) => box.bottom - ((v - low) / (high - low)) * (box.bottom - box.top);
  const published = Math.min(box.right, Math.max(box.left, x(card.year + 1)));
  const flip = published > width / 2;
  const every = Math.max(1, Math.ceil((blocks.length * 44) / (box.right - box.left)));
  return (
    <svg className={`chart ${className}`} viewBox={`0 0 ${width} ${height}`} aria-hidden="true">
      {card.fake && (
        <text className={`watermark ${className === "narrow" ? "slim" : ""}`} x={(box.left + box.right) / 2} y={height / 2} textAnchor="middle">
          DEMO DATA
        </text>
      )}
      {marks.map((v) => (
        <g key={v}>
          <path className={v === 0 ? "zero" : "grid"} d={`M${box.left} ${y(v)}H${box.right}`} />
          <text x={box.left - 7} y={y(v) + 4} textAnchor="end">
            {percent(v, 2)}
          </text>
        </g>
      ))}
      {blocks.map((block, i) => {
        const [from, to, value] = [x(block.first_year), x(block.last_year + 1), average(block)];
        return (
          <g key={block.first_year}>
            <rect className="bar" x={from + 1.5} y={Math.min(y(value), y(0))} width={to - from - 3} height={Math.abs(y(value) - y(0))}>
              <title>{`${years(block.first_year, block.last_year)}: ${percent(value)} a month`}</title>
            </rect>
            {i % every === 0 && (
              <text x={from} y={height - 6}>
                {block.first_year}
              </text>
            )}
          </g>
        );
      })}
      <path className="published" d={`M${published} 18V${box.bottom}`} />
      <text className="strong" x={published + (flip ? -6 : 6)} y={28} textAnchor={flip ? "end" : "start"}>
        {`After publication in ${card.year}`}
      </text>
    </svg>
  );
}

/** In place of the monthly chart, for a strategy whose monthly returns may not be passed on. */
export function BlockChart({ card, blocks }: { card: Card; blocks: Block[] }) {
  return (
    <figure className="sheet" style={{ margin: 0 }}>
      <header>
        <h2>Average monthly return over blocks of years</h2>
        <p className="small">
          Each bar is the average month of a block of at least five years, before costs, beyond what the strategy is compared
          with. The red line marks the end of the publication year, which may fall inside a block.
        </p>
      </header>
      {blocks.length > 0 ? (
        <>
          <Plot card={card} blocks={blocks} width={690} className="wide" />
          <Plot card={card} blocks={blocks} width={320} className="narrow" />
        </>
      ) : (
        <p>The record is too short for a block of five years.</p>
      )}
      <figcaption className="small">{card.series_note}</figcaption>
      {blocks.length > 0 && (
        <details>
          <summary>The same numbers as a table</summary>
          <div className="scroll" role="region" aria-label="Returns by block of years" tabIndex={0}>
            <table>
              <thead>
                <tr>
                  <th scope="col">Years</th>
                  <th scope="col" className="num">Months</th>
                  <th scope="col" className="num">All months added up</th>
                  <th scope="col" className="num">Average month</th>
                </tr>
              </thead>
              <tbody>
                {blocks.map((block) => (
                  <tr key={block.first_year}>
                    <th scope="row">{years(block.first_year, block.last_year)}</th>
                    <td className="num">{block.months}</td>
                    <td className="num">{percent(block.sum, 1)}</td>
                    <td className="num">{percent(average(block))}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </details>
      )}
    </figure>
  );
}
