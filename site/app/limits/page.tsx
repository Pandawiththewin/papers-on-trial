import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Limits",
  description: "What the data, the missing costs, the statistics and the AI agents mean for what this project can claim.",
};

const GROUPS: [string, string[]][] = [
  ["The data", [
    "The returns come from public sources that someone else computed, such as Ken French's data library. We rebuilt the rules that decide when to trade, not the returns. A mistake in a source is a mistake here.",
    "The sources revise their files and do not keep the old ones, so another download could give slightly different numbers. Each result records a fingerprint of the files it used.",
    "Free data does not always match what a paper used. Where a rule had to be changed to fit, for example from prices at 2 pm to prices at the close, the paper's page says so.",
    "Some strategies cannot be checked against the number in their paper, because free data cannot rebuild it. Their pages say so.",
  ]],
  ["The costs", [
    "Every strategy is shown before trading costs, because no researched cost exists for trading a whole market decades ago. Real trading would have earned less.",
    "The break-even cost says how much cost a strategy could have borne. It does not say what trading did cost.",
  ]],
  ["The statistics", [
    "The years after publication are often too few to tell a small real effect from none, so \"too early to tell\" is a common and honest answer.",
    "These are 15 strategies for whole markets. They say nothing about the many papers on picking single stocks.",
    "The rules are fixed before this project computes its own results, but not blind: how some of these strategies did later is already published, and some of it was seen while the project was designed. The repository lists what was seen.",
    "A test on the years after publication is a test on recorded history. It says nothing certain about the years to come.",
  ]],
  ["The AI", [
    "The AI models have probably seen these papers, and work about them, in their training, so they cannot be treated as fresh readers.",
    "The reader, the coder and the breaker come from one model family and can share the same blind spots.",
    "Each paper has one reader. The breaker reads the rules against the paper as a second reading, but it sees the first one before it forms its own, which is weaker than two separate readings.",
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
