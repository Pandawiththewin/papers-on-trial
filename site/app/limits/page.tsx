import type { Metadata } from "next";

export const metadata: Metadata = { title: "Limits" };

const GROUPS: [string, string[]][] = [
  ["The data", [
    "Everything rests on one copy of the data, downloaded once; another copy could give slightly different numbers.",
    "Company accounts are today's corrected versions, not the figures investors saw at the time.",
    "Some industry codes in the stock data were filled in later, which no test of ours can undo.",
    "Stock prices and company accounts are matched with hindsight, by security number, because the usual commercial matching table is not available to us.",
    "The stock data comes in a new format that differs slightly from the files the papers used.",
  ]],
  ["The costs", [
    "Trading costs before 2001 are rough estimates, because daily closing quotes are used only from May 2001.",
    "Strategies that trade the whole market have no cost estimate at all and are shown before costs.",
    "Costs leave out price impact (a large order moving the price against itself) and the fees for selling short, so real trading would have earned less.",
  ]],
  ["The statistics", [
    "The years after publication are often too few to tell a small real effect from none, so \"too early to tell\" is a common and honest answer.",
    "The rules were fixed before this project computed its own results, but not blind: how many of these papers did later is already published, and some of those figures were seen while the project was designed.",
  ]],
  ["The AI", [
    "The AI models have probably seen these papers, and work about them, in their training, so they cannot be treated as fresh readers.",
    "The three AI roles come from one model family and can share the same blind spots.",
  ]],
  ["The wall around licensed data", [
    "It protects against accidents and careless code, not against code written to leak on purpose.",
    "A signature on a result shows that it was not changed afterwards, not that the numbers are right.",
  ]],
];

export default function Limits() {
  return (
    <div className="wrap prose">
      <h1>What this project cannot tell you</h1>
      <p>This is research, not investment advice. The project places no trades.</p>
      {GROUPS.map(([title, items]) => (
        <section key={title} style={{ display: "grid", gap: "0.75rem" }}>
          <h2>{title}</h2>
          <ul>
            {items.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </section>
      ))}
    </div>
  );
}
