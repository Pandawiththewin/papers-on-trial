import { OutcomeLabel } from "@/components/Outcome";
import { PooledChart } from "@/components/PooledChart";
import { Scoreboard } from "@/components/Scoreboard";
import { GLYPH_LIMIT } from "@/components/WindowGlyph";
import { OUTCOMES } from "@/lib/contract";
import { names, percent } from "@/lib/format";
import { siteData } from "@/lib/load";
import { COSTS_EXCLUDED, OUTCOME_MEANING } from "@/lib/words";

export default function Home() {
  const { board } = siteData();
  const { totals } = board;
  return (
    <>
      <section className="wrap hero">
        <div className="hero-text">
          <h1>A strategy was published. Did it keep working?</h1>
          <p>
            Papers on Trial takes {totals.planned} published trading-strategy papers, turns each one&apos;s rules into code,
            and tests it on the years the authors studied. Then it runs the same code on the years after publication, with
            trading costs, and gives the paper one of five outcomes whose rules were fixed in advance.
          </p>
          <p className="small">
            {totals.finished} of {totals.planned} papers have an outcome.
            {board.provisional && " Every outcome shown here is provisional until all of them are in."}
          </p>
        </div>
        <PooledChart pooled={totals.pooled} fake={board.fake} />
      </section>

      <section className="wrap band" aria-labelledby="outcomes">
        <h2 id="outcomes">Papers per outcome</h2>
        <dl className="tally">
          {OUTCOMES.map((outcome) => (
            <div key={outcome}>
              <dt>
                <OutcomeLabel outcome={outcome} />
              </dt>
              <dd className="count">{totals.outcomes[outcome]}</dd>
              <dd className="ticks" aria-hidden="true">
                {Array.from({ length: totals.outcomes[outcome] }, (_, i) => (
                  <i key={i} />
                ))}
              </dd>
              <dd className="small">{OUTCOME_MEANING[outcome]}</dd>
            </div>
          ))}
        </dl>
      </section>

      <section className="wrap band" id="scoreboard" aria-labelledby="scoreboard-title">
        <div className="intro">
          <h2 id="scoreboard-title">Scoreboard</h2>
          <p>
            Listed by outcome, then by the Sharpe ratio after publication: average return divided by how much it swings,
            per year. That ratio is descriptive, not tested. Open a paper to see its rules, its chart and its checks.
          </p>
          <p className="small">
            Returns are averages per month, after costs where a cost series exists. {COSTS_EXCLUDED} Papers tagged
            &quot;before costs&quot; have none. In the small bars the red line is publication, and a bar stops at{" "}
            {percent(GLYPH_LIMIT, 0)} a month. &quot;n/a&quot; means too few months, or an original return too weak to take a
            share of.
          </p>
        </div>
        <Scoreboard papers={board.papers} />
        {board.not_tested.length > 0 && (
          <div className="intro">
            <h3>Not tested</h3>
            <ul className="plain">
              {board.not_tested.map((p) => (
                <li key={p.id}>
                  {p.title}, {names(p.authors)} ({p.year}). {p.reason}
                </li>
              ))}
            </ul>
          </div>
        )}
      </section>
    </>
  );
}
