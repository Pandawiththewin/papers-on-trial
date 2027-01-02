import type { Metadata } from "next";
import { BlockChart } from "@/components/BlockChart";
import { CumulativeChart } from "@/components/CumulativeChart";
import { OutcomeLabel } from "@/components/Outcome";
import { PageLink } from "@/components/PageLink";
import { FINISHED, WINDOWS, type Card, type Stat, type UnfinishedPaper } from "@/lib/contract";
import { fixed, names, paperName, percent, years } from "@/lib/format";
import { siteData } from "@/lib/load";
import {
  BREAK_EVEN, CHECK_LABEL, COSTS_EXCLUDED, EVIDENCE_LABEL, EVIDENCE_MEANING, KIND_LABEL, OUTCOME_LABEL, REPLICATION_LABEL,
  REPLICATION_MEANING, REPOSITORY, STATE_LABEL, STATE_MEANING, TAG_LABEL, TAG_MEANING, WHY_BEFORE_COSTS, WINDOW_LABEL,
} from "@/lib/words";

type Props = { params: Promise<{ id: string }> };

export const dynamicParams = false;
export const generateStaticParams = () => {
  const { cards, unfinished } = siteData();
  return [...cards.keys(), ...unfinished.keys()].map((id) => ({ id }));
};

async function paperOf({ params }: Props): Promise<Card | UnfinishedPaper> {
  const { id } = await params;
  const { cards, unfinished } = siteData();
  const paper = cards.get(id) ?? unfinished.get(id);
  if (!paper) throw new Error(`no paper ${id}`);
  return paper;
}

export async function generateMetadata(props: Props): Promise<Metadata> {
  const paper = await paperOf(props);
  return { title: paper.title ?? paperName(paper) };
}

function Retained({ card }: { card: Card }) {
  const { retained } = card;
  if (!retained)
    return <p>The share of the original return that was kept is not shown, because the original return did not pass its own test, or too few months have passed since.</p>;
  return (
    <p>
      Share of the original return kept after publication: <strong>{percent(retained.share, 0)}</strong>
      {retained.low !== null && retained.high !== null
        ? ` (${percent(retained.level, 0)} interval: ${percent(retained.low, 0)} to ${percent(retained.high, 0)}).`
        : ". The original return is too uncertain to put limits on this share."}
    </p>
  );
}

function WindowTable({ card }: { card: Card }) {
  const net = card.windows.own.net !== null;
  const cells = (stat: Stat) => [
    <td key="m" className="num">{percent(stat.mean)}</td>,
    <td key="t" className="num">{fixed(stat.t_stat)}</td>,
  ];
  return (
    <section className="sheet">
      <h2>The three windows</h2>
      <div className="scroll" role="region" aria-label="Returns in the three windows" tabIndex={0}>
        <table>
          <thead>
            <tr>
              <th scope="col">Years</th>
              <th scope="col" className="num">Months</th>
              <th scope="col" className="num">Before costs, a month</th>
              <th scope="col" className="num">t-statistic</th>
              {net && <th scope="col" className="num">After costs, a month</th>}
              {net && <th scope="col" className="num">t-statistic</th>}
            </tr>
          </thead>
          <tbody>
            {WINDOWS.map((name) => {
              const w = card.windows[name];
              return (
                <tr key={name}>
                  <th scope="row">
                    {WINDOW_LABEL[name]}
                    <span className="tags">{years(w.first_year, w.last_year)}</span>
                  </th>
                  <td className="num">{w.months}</td>
                  {cells(w.gross)}
                  {w.net && cells(w.net)}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p className="small">
        A t-statistic says how far an average is from zero, measured in units of its own uncertainty; about 2 or more is hard
        to get by luck in a single test. {card.kind === "market" && "Returns are beyond what the strategy is compared with. "}Windows with fewer than 20 months show n/a. {net && COSTS_EXCLUDED}
      </p>
      <Retained card={card} />
      <p>
        Sharpe ratio after publication, {net ? "after" : "before"} costs: <strong>{fixed(card.sharpe_post)}</strong>{" "}
        (descriptive, not tested).
      </p>
    </section>
  );
}

function Costs({ card }: { card: Card }) {
  const { costs } = card;
  if (!costs)
    return (
      <section className="sheet">
        <h2>Trading costs</h2>
        <p>None. Only published portfolio returns were available, so this paper is shown before costs.</p>
      </section>
    );
  if (costs.kind === "market")
    return (
      <section className="sheet">
        <h2>Trading costs</h2>
        <p>
          {WHY_BEFORE_COSTS} {BREAK_EVEN}
        </p>
        <dl className="facts">
          <div><dt>Position changes after publication</dt><dd>{costs.position_changes}</dd></div>
          <div><dt>Break-even cost of one purchase or one sale (n/a if there was no return above zero to use up)</dt><dd>{percent(costs.break_even_one_way)}</dd></div>
        </dl>
      </section>
    );
  const { shares } = costs;
  const scaled = (run: { outcome: Card["outcome"]; changes: boolean }) =>
    `${OUTCOME_LABEL[run.outcome]} (${run.changes ? "changes" : "no change"})`;
  return (
    <section className="sheet">
      <h2>Trading costs</h2>
      <p>
        Each trade is charged half of the stock&apos;s bid-ask spread, the gap between its buying and selling price. Where
        those spreads came from, as shares of all trading:
      </p>
      <dl className="facts">
        <div><dt>From closing quotes</dt><dd>{percent(shares?.closing_quotes ?? null, 0)}</dd></div>
        <div><dt>Estimated from prices and volume</dt><dd>{percent(shares?.estimated ?? null, 0)}</dd></div>
        <div><dt>Borrowed from a similar stock</dt><dd>{percent(shares?.similar_stock ?? null, 0)}</dd></div>
        <div><dt>Rule of thumb</dt><dd>{percent(shares?.rule_of_thumb ?? null, 0)}</dd></div>
      </dl>
      <div className="scroll" role="region" aria-label="Trading in the three windows" tabIndex={0}>
        <table>
          <thead>
            <tr>
              <th scope="col">Years</th>
              <th scope="col" className="num">Bought side replaced, a month</th>
              <th scope="col" className="num">Sold side replaced, a month</th>
              <th scope="col" className="num">Average spread paid</th>
            </tr>
          </thead>
          <tbody>
            {WINDOWS.map((name) => (
              <tr key={name}>
                <th scope="row">{WINDOW_LABEL[name]}</th>
                <td className="num">{percent(costs.windows[name]?.turnover_long ?? null, 0)}</td>
                <td className="num">{percent(costs.windows[name]?.turnover_short ?? null, 0)}</td>
                <td className="num">{percent(costs.windows[name]?.spread_paid ?? null)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <h3>If costs were different</h3>
      <dl className="facts">
        <div><dt>At half the cost</dt><dd>{scaled(costs.half)}</dd></div>
        <div><dt>At double the cost</dt><dd>{scaled(costs.double)}</dd></div>
      </dl>
      <p className="small">{COSTS_EXCLUDED}</p>
    </section>
  );
}

const RESULT = { pass: "Pass", fail: "Fail", not_applicable: "Not applicable" };

function Checks({ card }: { card: Card }) {
  const { checks } = card;
  return (
    <section className="sheet">
      <h2>Checks</h2>
      {checks.lookahead.length > 0 ? (
        <>
          <p>Look-ahead checks ask whether the code ever uses information from the future.</p>
          <ul className="rules checks">
            {checks.lookahead.map(({ name, result }) => (
              <li key={name}>
                {CHECK_LABEL[name]} <strong className={result}>{RESULT[result]}</strong>
              </li>
            ))}
          </ul>
        </>
      ) : (
        <p>No look-ahead checks, because none of our own code computed this strategy.</p>
      )}
      {checks.lookahead.length > 0 && (
        <p className="small">
          A paper&apos;s code must also pass the checks on made-up data before it is frozen. A check is listed here only where a
          record of its result is kept.
        </p>
      )}
      {(checks.stocks_long || checks.stocks_short || checks.thin_months !== null) && (
        <dl className="facts">
          {checks.stocks_long && <div><dt>Stocks bought, on average</dt><dd>{checks.stocks_long}</dd></div>}
          {checks.stocks_short && <div><dt>Stocks sold short, on average</dt><dd>{checks.stocks_short}</dd></div>}
          {checks.thin_months !== null && <div><dt>Early months left out because too few stocks were held or a few weighed too much</dt><dd>{checks.thin_months}</dd></div>}
        </dl>
      )}
    </section>
  );
}

function Sources({ card }: { card: Pick<Card, "links" | "fake"> }) {
  const items = [
    ["Rules file", card.links.spec],
    ["Code", card.links.code],
    ["Review: attempts to break the code", card.links.review],
  ] as const;
  return (
    <section className="sheet">
      <h2>Files</h2>
      <ul className="rules">
        {items.map(([label, path]) => (
          <li key={label}>
            {path === null ? (
              `${label}: not available`
            ) : card.fake ? (
              <>{label} <code>{path}</code></>
            ) : (
              <a href={`${REPOSITORY}/blob/main/${path}`}>{label}</a>
            )}
          </li>
        ))}
      </ul>
      {card.fake && <p className="small">These files do not exist. A real card links to the repository here.</p>}
    </section>
  );
}

/** A paper without an outcome: how far it has come, and no result. */
function Unfinished({ paper }: { paper: UnfinishedPaper }) {
  return (
    <article className="wrap">
      <header className="card-head">
        <div>
          <p className="small"><PageLink href="/#scoreboard">All papers</PageLink></p>
          <h1 style={{ fontSize: "clamp(1.75rem, 1.3rem + 1.8vw, 2.6rem)" }}>{paper.title ?? `${names(paper.authors)} (${paper.year})`}</h1>
          <p>{names(paper.authors)}, {paper.year}. {paper.journal}.</p>
          <p className="small">{KIND_LABEL[paper.kind]}</p>
        </div>
        <div className="ruling">
          <p><strong>{STATE_LABEL[paper.state]}</strong></p>
          <p>{STATE_MEANING[paper.state]}</p>
          {paper.not_tested_reason && <p>{paper.not_tested_reason}</p>}
        </div>
      </header>
      <Sources card={paper} />
    </article>
  );
}

export default async function PaperPage(props: Props) {
  const card = await paperOf(props);
  if (card.state !== FINISHED) return <Unfinished paper={card} />;
  const ratio = card.paper_ratio;
  return (
    <article className="wrap">
      <header className="card-head">
        <div>
          <p className="small"><PageLink href="/#scoreboard">All papers</PageLink></p>
          <h1 style={{ fontSize: "clamp(1.75rem, 1.3rem + 1.8vw, 2.6rem)" }}>{card.title}</h1>
          <p>{names(card.authors)}, {card.year}. {card.journal}.</p>
          <p className="small">{KIND_LABEL[card.kind]}{card.category && `, ${card.category}`}</p>
        </div>
        <div className="ruling">
          <OutcomeLabel outcome={card.outcome} tags={card.tags} provisional={card.provisional} />
          <p>{card.reason}</p>
          {card.negative_since_publication && <p>The return since publication is negative.</p>}
          {card.tags.length > 0 && (
            <ul className="plain small">
              {card.tags.map((tag) => <li key={tag}><strong>{TAG_LABEL[tag]}:</strong> {TAG_MEANING[tag]}</li>)}
            </ul>
          )}
          {card.provisional && <p className="small">Provisional: outcomes are final only when every paper has a result or is recorded as not tested, and all are judged together.</p>}
          {card.windows.own.net && <p className="small">{COSTS_EXCLUDED}</p>}
        </div>
      </header>
      <div className="columns">
        <div>
          {card.blocks ? <BlockChart card={card} blocks={card.blocks} /> : <CumulativeChart card={card} />}
          <WindowTable card={card} />
          <section className="sheet">
            <h2>The rules</h2>
            <p>
              {card.kind === "market" ? "The series and dates the rule looks at" : "What the stocks are ranked by"}, as named in the
              rules file: {card.signal}
            </p>
            <ol className="rules">
              {card.rules.map((rule) => (
                <li key={rule.id}>
                  {rule.text}
                  <span className="small">
                    {rule.id}. {rule.basis === "stated" ? "Stated by the authors" : "Our translation"} ({rule.source})
                  </span>
                </li>
              ))}
            </ol>
            <h3>Where the paper was unclear</h3>
            {card.ambiguities.length === 0 ? (
              <p>Nothing was recorded as unclear.</p>
            ) : (
              <ul className="rules">
                {card.ambiguities.map((a) => (
                  <li key={a.question}>
                    {a.question}
                    <span><strong>Our choice:</strong> {a.choice}</span>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </div>
        <div>
          <section className="sheet">
            <h2>How much we built ourselves</h2>
            <h3>{EVIDENCE_LABEL[card.evidence]}</h3>
            <p>{EVIDENCE_MEANING[card.evidence]} {card.evidence_note}</p>
            <h3>Check against the number in the paper: {REPLICATION_LABEL[card.replication].toLowerCase()}</h3>
            <p>{REPLICATION_MEANING[card.replication]} {card.replication_note}</p>
            {ratio && (
              <p>
                Our number divided by the paper&apos;s: {fixed(ratio.mean)} for the average return and {fixed(ratio.t_stat)} for
                the t-statistic.
              </p>
            )}
          </section>
          <Costs card={card} />
          <Checks card={card} />
          <Sources card={card} />
        </div>
      </div>
    </article>
  );
}
