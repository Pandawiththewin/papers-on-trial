import type { Metadata } from "next";
import { OutcomeLabel } from "@/components/Outcome";
import { PageLink } from "@/components/PageLink";
import type { Outcome } from "@/lib/contract";
import { monthName } from "@/lib/format";
import { siteData } from "@/lib/load";
import { BREAK_EVEN, EVIDENCE_LABEL, EVIDENCE_MEANING, WHY_BEFORE_COSTS } from "@/lib/words";

export const metadata: Metadata = {
  title: "Method",
  description: "Who reads, codes and attacks each paper, how a strategy is run on real data, and the rules for the outcomes.",
};

const ROLES: [string, string][] = [
  ["The librarian", "Finds a free and legal copy of the paper and records where it came from. It tells nobody what the paper says."],
  ["The reader", "One reader per paper. It writes down the exact rules, with page references, and lists what the paper leaves unclear. Each rule is marked as stated by the authors or as our translation. The numbers the paper reports go in a separate file. The reader does not use the web."],
  ["The coder", "Turns the rules into code without ever seeing the paper or the numbers it reports, and tests the code on made-up data."],
  ["The breaker", "Works in two stages. First, before any code exists, it holds the rules against the paper, as a second reading, and writes tests. Then it attacks the code. What it finds is published, failures included."],
  ["The lead", "Runs the project and settles every open point in writing, with the reason: the reading closest to the paper's words, never the one expected to earn more."],
];

const STEPS = [
  "Write the rules, and list everything the paper leaves unclear with the choice made.",
  "Hold the rules against the paper a second time, and settle what is found.",
  "Write the code from the rules, on made-up data.",
  "Attack the code, and run the checks against using the future.",
  "Freeze the rules and the code by recording a fingerprint of each file.",
  "Check the strategy on the paper's own years. The data is cut off where those years end, and the result is compared with the number in the paper. There are at most three such runs.",
  "Run all years, once. This is the sealed run, and it is never repeated.",
  "When every paper has a result or is recorded as not tested, judge them together.",
];

const CHECKS = [
  "Cut the data at a date: nothing decided before it may change.",
  "Turn all data after a date into garbage: earlier decisions may not move.",
  "Remove all data after the paper's own years: the results in those years must stay the same.",
  "Run on made-up markets with nothing to find: no profit may appear.",
  "Search the code for known bad patterns.",
];

const RULES: [Outcome, string][] = [
  ["never_worked", "In the paper's own years, the t-statistic is below 1.96."],
  ["too_early", "There are fewer than 120 months after publication."],
  ["still_works", "The return after publication is above zero and passes the luck adjustment. It is tagged \"weaker\" if it also fell by more than luck explains."],
  ["faded", "The return after publication is lower than in the paper's own years, and the difference passes the luck adjustment."],
  ["too_early", "Anything else. The card shows the share of the original return that is left, and which way it leans: \"still works\" if at least half is left, otherwise \"faded\"."],
];

const List = ({ items }: { items: string[] }) => items.map((text) => <li key={text}>{text}</li>);

export default function Method() {
  const { board } = siteData();
  const { planned } = board.totals;
  return (
    <div className="wrap prose">
      <h1>How a paper is tried</h1>
      <p>
        Version 1 covers {planned} published strategies that trade whole markets, or ready-made groups of shares. Every paper
        goes through the same steps, and the rules for the outcome are fixed and published before the first real run. A paper
        adds only a file of rules and one small function. Everything else (dates, returns, statistics, the outcome) is one
        shared engine that no single paper can change.
      </p>
      {board.protocol_version === "draft" && (
        <p><strong>Today the rules are still drafts, and no strategy has been run on real data.</strong></p>
      )}

      <h2>Who does what</h2>
      <p>
        All of them are AI agents from one model family (Claude). Each is shown only what its job needs. The reader, the coder
        and the breaker are three different models where usage allows, and each case records which model did which step.
      </p>
      <dl>
        {ROLES.map(([name, job]) => (
          <div key={name}>
            <dt>{name}</dt>
            <dd>{job}</dd>
          </div>
        ))}
      </dl>
      <p>
        Nothing runs on real data before the rules and the code are frozen. Models from one family share blind spots, so a
        strategy is accepted on computed checks, not on the agents&apos; opinions. One reader and a breaker are weaker than two
        separate readers, because the breaker sees the first reading before it forms its own.
      </p>

      <h2>The steps</h2>
      <ol><List items={STEPS} /></ol>

      <h2>The check on the paper&apos;s own years</h2>
      <p>
        If our version does not come close to the number in the paper, something is wrong with it. The cause may be looked for
        in the paper&apos;s own years only, never in a later year. If the third run fails too, the paper is listed as not tested.
      </p>
      <p>
        Some papers cannot be checked this way, because free data cannot rebuild the number they print. Such a strategy is still
        tested, and its page says that it was not checked against the paper&apos;s number, and why.
      </p>

      <h2>How much we built ourselves</h2>
      <p>
        <strong>{EVIDENCE_LABEL.public_series}.</strong> {EVIDENCE_MEANING.public_series} Examples are Ken French&apos;s market
        factor (the return of the whole US stock market) and his ten momentum portfolios (shares grouped by their past returns).
        Each card names whose returns it rests on. No strategy here is rebuilt from scratch.
      </p>

      <h2>Checks against using the future</h2>
      <p>
        A test on past data is worthless if the code peeks at information nobody had yet. The engine owns every date
        calculation, and holds back a number that was published late until the delay written in the rules has passed. Each
        strategy also has to pass these checks:
      </p>
      <ul><List items={CHECKS} /></ul>

      <h2>What a strategy is measured against</h2>
      <p>
        Each strategy is judged by the comparison its own paper makes: against simply holding the same market, against a fixed
        mix, or against the paper&apos;s own control. So a rule gets no credit for a rising market that anyone could have held.
      </p>

      <h2>Trading costs</h2>
      <p>
        {WHY_BEFORE_COSTS} {BREAK_EVEN} A strategy that trades often and has a low break-even cost may have earned nothing in practice.
      </p>

      <h2>Three windows</h2>
      <p>
        Returns are split by calendar year: the years the paper studied, the gap up to and including the year it was published,
        and everything after, through {monthName(board.data_through)}. All three are recorded history. Nothing is traded, and
        nothing is tested on the future.
      </p>

      <h2>The outcome rules</h2>
      <p>
        The rows are read from the top and the first one that fits decides. A t-statistic says how far an average is from zero,
        in units of its own uncertainty. All returns are before trading costs.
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

      <h2>Not tested</h2>
      <p>
        A paper gets no outcome when data it needs cannot be had for free, when our version fails the check on the paper&apos;s
        own years three times, or when its rule changes position fewer than 20 times after publication. Its page gives the
        reason. It stays in the count of {planned}, and no other paper takes its place once the rules are frozen.
      </p>

      <h2>Luck across {planned} tests</h2>
      <p>
        Test {planned} strategies and one may look good by chance, so the bar is raised to allow for the number of tests (the
        Benjamini-Hochberg method at 5%). In plain words: of the strategies labelled &quot;still works&quot;, on average no more
        than about 1 in 20 should be there by luck. Labels that also pass a second check, which reshuffles calendar months many
        times, get the tag &quot;robust&quot;. Because the bar depends on all papers, every label is provisional until all of them
        are in.
      </p>
      <p>
        &quot;Too early to tell&quot; is a likely outcome for many papers, because ten to twenty years of data cannot separate a modest
        real effect from zero. The firmer statement is the average over all tested papers on
        the <PageLink href="/">front page</PageLink>, shown once they have been judged together. It can show that returns fell,
        not why. The <PageLink href="/limits/">limits</PageLink> are on their own page.
      </p>

      <h2>Not part of version 1</h2>
      <p>
        The project was first planned for 100 papers, 85 of them about picking single stocks. Those need licensed data that could
        not be used in time, so the owner cut them on 1 January 2027, before any result on real data existed. The code for them
        (trading costs, company accounts, a locked drive for licensed data) stays in the repository, tested on made-up data only.
      </p>
    </div>
  );
}
