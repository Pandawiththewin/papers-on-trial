import { OutcomeLabel } from "@/components/Outcome";
import { PooledChart } from "@/components/PooledChart";
import { Scoreboard } from "@/components/Scoreboard";
import { PageLink } from "@/components/PageLink";
import { GLYPH_LIMIT } from "@/components/WindowGlyph";
import { MARKET_OUTCOMES, STATES } from "@/lib/contract";
import { monthName, paperName, percent } from "@/lib/format";
import { siteData } from "@/lib/load";
import { OUTCOME_MEANING, STATE_LABEL, STATE_MEANING, WHY_BEFORE_COSTS } from "@/lib/words";

export default function Home() {
  const { board } = siteData();
  const { totals } = board;
  const notTested = board.unfinished.filter((p) => p.state === "not_tested").length;
  return (
    <>
      <section className="wrap hero">
        <div className="hero-text">
          <h1>A strategy was published. Did it keep working?</h1>
          <p>
            Papers on Trial takes {totals.planned} published strategies that trade whole markets, or ready-made groups of
            shares, and never pick single stocks. It turns each paper&apos;s rule into code and tests it on the years the
            authors studied. Then it runs the same code on the years after the paper came out, up to{" "}
            {monthName(board.data_through)}. All of that is recorded history: nothing is traded, and nothing is tested on the
            future.
          </p>
          <p>
            Each paper gets one of four outcomes, by rules that are fixed and published before the first real run, or is listed
            as not tested, with the reason.
          </p>
          <p className="small">
            {totals.finished} of {totals.planned} papers have an outcome.
            {board.protocol_version === "draft" && " The rules are still drafts, and no strategy has been run on real data."}
            {board.provisional && totals.finished > 0 &&
              ` Every outcome shown here is provisional until each of the ${totals.planned} papers has a result or is recorded as not tested.`}
          </p>
        </div>
        {totals.pooled ? (
          <PooledChart pooled={totals.pooled} fake={board.fake} />
        ) : totals.pooled_market ? (
          <PooledChart pooled={{ ...totals.pooled_market, net: null }} fake={board.fake} />
        ) : (
          <p className="sheet">
            {totals.finished === 0
              ? "No paper has an outcome yet, so there is no average to show."
              : "The average over all papers is shown once every paper is finished and all are judged together."}
          </p>
        )}
      </section>
      {totals.pooled && totals.pooled_market && (
        <section className="wrap band">
          <PooledChart pooled={{ ...totals.pooled_market, net: null }} fake={board.fake} />
        </section>
      )}

      <section className="wrap band" aria-labelledby="outcomes">
        <h2 id="outcomes">Papers per outcome</h2>
        <dl className="tally">
          {MARKET_OUTCOMES.map((outcome) => (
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
          <div>
            <dt>{STATE_LABEL.not_tested}</dt>
            <dd className="count">{notTested}</dd>
            <dd className="ticks" aria-hidden="true">
              {Array.from({ length: notTested }, (_, i) => (
                <i key={i} />
              ))}
            </dd>
            <dd className="small">No fair test was possible. The paper stays in the count, and its page gives the reason.</dd>
          </div>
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
            Returns are averages per month, beyond what the strategy is compared with. {WHY_BEFORE_COSTS} Each paper&apos;s page gives the cost that would have used up its return. In the small bars the red line is publication, and a bar stops at{" "}
            {percent(GLYPH_LIMIT, 0)} a month. &quot;n/a&quot; means too few months, or an original return too weak to take a
            share of.
          </p>
        </div>
        {board.papers.length > 0 ? <Scoreboard papers={board.papers} provisional={board.provisional} /> : <p>No paper has an outcome yet.</p>}
        {board.unfinished.length > 0 && (
          <div className="intro">
            <h3>Papers without an outcome ({board.unfinished.length})</h3>
            {STATES.filter((state) => board.unfinished.some((p) => p.state === state)).map((state) => (
              <section key={state}>
                <h4>{STATE_LABEL[state]}</h4>
                <p className="small">{STATE_MEANING[state]}</p>
                <ul className="plain">
                  {board.unfinished.filter((p) => p.state === state).map((p) => (
                    <li key={p.id}>
                      <PageLink href={`/papers/${p.id}/`}>{paperName(p)}</PageLink>
                    </li>
                  ))}
                </ul>
              </section>
            ))}
          </div>
        )}
      </section>
    </>
  );
}
