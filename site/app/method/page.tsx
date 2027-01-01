import type { Metadata } from "next";
import { OutcomeLabel } from "@/components/Outcome";
import { PageLink } from "@/components/PageLink";
import { EVIDENCE, type Outcome } from "@/lib/contract";
import { CHECK_LABEL, COSTS_EXCLUDED, EVIDENCE_LABEL, EVIDENCE_MEANING } from "@/lib/words";

export const metadata: Metadata = { title: "Method" };

const RULES: [Outcome, string][] = [
  ["never_worked", "Before costs, in the paper's own years, the t-statistic is below 1.96 in our checked rebuild, and the outside series for the same signal fails too. If there is no outside series, two independent rebuilds must agree."],
  ["too_early", "There are fewer than 120 months after publication."],
  ["still_works", "The return after publication, net of costs, is positive and passes the luck adjustment. It is tagged \"weaker\" if it also fell by more than luck explains."],
  ["no_profit_after_costs", "Once costs are taken off, the t-statistic in the paper's own years is below 1.96."],
  ["faded", "The return after publication is lower than in the paper's own years, and the difference passes the luck adjustment."],
  ["too_early", "Anything else. The card shows the share of the original return that is left, and which way it leans: \"still works\" if at least half is left, otherwise \"faded\"."],
];

export default function Method() {
  return (
    <div className="wrap prose">
      <h1>How a paper is tried</h1>
      <p>
        Every paper goes through the same steps, and the rules for the outcome are fixed and published before results are
        seen. A paper adds only a file of rules and one small function. Everything else (dates, portfolios, costs,
        statistics, the outcome) is one shared engine that no single paper can change.
      </p>

      <h2>Three AI roles that are kept apart</h2>
      <p>All three are AI agents from one model family (Claude). Each is shown only what its job needs.</p>
      <dl>
        <dt>The reader</dt>
        <dd>Reads the paper and writes down its exact rules, with page references. Each rule is marked as stated by the authors or as our translation. The numbers the paper reports go in a separate file.</dd>
        <dt>The coder</dt>
        <dd>Turns the rules into code without seeing the paper or the numbers it reports, and tests the code on made-up data.</dd>
        <dt>The breaker</dt>
        <dd>Writes tests before seeing the code, then tries to break the code. What it finds is published, failures included.</dd>
      </dl>
      <p>
        No role sees any result. Three roles from one family share blind spots, so a rebuild is accepted on computed checks and
        outside numbers, not on the agents&apos; opinions.
      </p>

      <h2>The steps</h2>
      <ol>
        <li>Write the rules, and list everything the paper leaves unclear with the choice made.</li>
        <li>Build the code on made-up data.</li>
        <li>Attack the code, and run the checks against using the future.</li>
        <li>Freeze the rules and the code by recording a fingerprint of each file.</li>
        <li>
          Check the rebuild on the paper&apos;s own years. It is compared with a public academic project, Open Source Asset
          Pricing, and with the number in the paper.
        </li>
        <li>Run all years once. The engine, not the paper&apos;s code, computes costs and the outcome.</li>
        <li>Publish the card.</li>
      </ol>
      <p>
        If a rebuild cannot be made to match, the paper is judged on returns or signals published by others, and its card says
        so, or it is listed as not tested with a reason.
      </p>

      <h2>How much we built ourselves</h2>
      <dl>
        {EVIDENCE.map((level) => (
          <div key={level}>
            <dt>{EVIDENCE_LABEL[level]}</dt>
            <dd>{EVIDENCE_MEANING[level]}</dd>
          </div>
        ))}
      </dl>

      <h2>Checks against using the future</h2>
      <p>
        A test on past data is worthless if the code peeks at information nobody had yet. The engine owns every date
        calculation, and each strategy also has to pass these checks:
      </p>
      <ul>
        {Object.values(CHECK_LABEL).map((text) => (
          <li key={text}>{text}.</li>
        ))}
      </ul>

      <h2>The wall around licensed data</h2>
      <p>
        The stock data comes under a licence that bars loading it into AI tools, so it sits on an encrypted drive that is
        unlocked only while no AI is running. Only a small signed report of portfolio-level numbers leaves it, which protects
        against accidents and careless code but not against code written to leak on purpose.
      </p>

      <h2>Trading costs</h2>
      <p>
        For stock strategies, each trade costs half of the stock&apos;s bid-ask spread (the gap between the price to buy and the
        price to sell) in that month, charged on every change in both sides of the portfolio. From May 2001 the spread comes
        from closing quotes. Before that it is estimated from prices and volume, with gaps filled from the most similar stock,
        and a rule of thumb by company size and period as the last resort.
      </p>
      <p>
        Each card shows the outcome again at half and at double the cost. {COSTS_EXCLUDED} Strategies that trade the whole
        market are shown before costs, in their own group, with the one-way cost that would use up their return.
      </p>

      <h2>Three windows</h2>
      <p>
        Returns are split by calendar year: the years the paper studied, the gap up to and including the year it was
        published, and everything after, through December 2025. Returns are measured as the stocks bought minus the
        stocks sold short, in the direction the paper predicts. Strategies that move in and out of the market are measured as
        the return beyond what their exposure to the market explains.
      </p>

      <h2>The outcome rules</h2>
      <p>
        The rows are read from the top and the first one that fits decides. A t-statistic says how far an average is from
        zero, in units of its own uncertainty.
      </p>
      <div className="scroll" role="region" aria-label="The outcome rules" tabIndex={0}>
        <table>
          <thead>
            <tr>
              <th scope="col">Order</th>
              <th scope="col">Outcome</th>
              <th scope="col">Rule</th>
            </tr>
          </thead>
          <tbody>
            {RULES.map(([outcome, rule], i) => (
              <tr key={rule}>
                <td>{i + 1}</td>
                <th scope="row"><OutcomeLabel outcome={outcome} /></th>
                <td>{rule}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p>
        Strategies with no return series after costs skip row 4 and carry the tag &quot;before costs&quot;. If our rebuild
        fails row 1 but the outside series passes, the fault is treated as ours and the paper is judged on the outside series.
      </p>

      <h2>Luck across 100 tests</h2>
      <p>
        Test 100 strategies and some will look good by chance, so the bar is raised to allow for the number of tests (the
        Benjamini-Hochberg method at 5%). In plain words: of the strategies labelled &quot;still works&quot;, about 1 in 20 is
        expected to be there by luck. Labels that also pass a second check, which reshuffles calendar months many times, get
        the tag &quot;robust&quot;.
      </p>
      <p>
        Many papers are expected to end as &quot;too early to tell&quot;, because ten to twenty years of data cannot separate a
        modest real effect from zero. The firmer statement is the average over all papers at the top of
        the <PageLink href="/">front page</PageLink>. It can show that returns fell, not why. The <PageLink href="/limits/">limits</PageLink> are
        on their own page.
      </p>
    </div>
  );
}
