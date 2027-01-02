/** The fixed words of the design document, in one place. */
import type { CheckName, Evidence, Kind, Outcome, Replication, State, Tag, WindowName } from "./contract.ts";

export const REPOSITORY = "https://github.com/Pandawiththewin/papers-on-trial";

export const OUTCOME_LABEL: Record<Outcome, string> = {
  still_works: "Still works",
  faded: "Faded",
  never_worked: "Never worked",
  no_profit_after_costs: "No profit after costs",
  too_early: "Too early to tell",
};
export const OUTCOME_MEANING: Record<Outcome, string> = {
  still_works: "Still positive after publication, net of costs, by more than luck explains.",
  faded: "Earned less after publication, by more than luck explains.",
  never_worked: "Our rebuild does not find the effect even in the paper's own years.",
  no_profit_after_costs: "Found in the paper's own years, but not once trading costs are taken off.",
  too_early: "The record after publication is too short or too noisy to say.",
};
export const TAG_LABEL: Record<Tag, string> = {
  weaker: "weaker",
  robust: "robust",
  before_costs: "before costs",
  leaning_still_works: "leaning still works",
  leaning_faded: "leaning faded",
};
export const TAG_MEANING: Record<Tag, string> = {
  weaker: "It still works, but it also fell by more than luck explains.",
  robust: "The outcome also passes a second, stricter luck check.",
  before_costs: "There is no return series after costs, so it was judged before costs.",
  leaning_still_works: "Undecided, but at least half of the original return is left.",
  leaning_faded: "Undecided, but less than half of the original return is left.",
};
export const EVIDENCE_LABEL: Record<Evidence, string> = {
  stock_level: "Rebuilt from stock-level data",
  public_series: "Rule rebuilt on public returns",
  their_signal: "Their signal, our portfolios",
  evaluated_only: "Evaluated only",
};
export const EVIDENCE_MEANING: Record<Evidence, string> = {
  stock_level: "Our code computed the signal and the portfolios from stock records (CRSP) and company accounts (Compustat).",
  public_series: "Our code applied the paper's rules to free public data. The rule that decides when to trade is rebuilt by this project. The returns it trades are not: they are the source's own figures.",
  their_signal:
    "The signal comes from Open Source Asset Pricing, a public academic project. Our code built the portfolios on CRSP stock returns, so the costs are ours.",
  evaluated_only:
    "The portfolio returns were computed and published by Open Source Asset Pricing, a public academic project. We only evaluated them, before costs.",
};
export const STATE_LABEL: Record<State, string> = {
  listed: "Listed",
  rules_written: "Rules written",
  coded: "Coded",
  waiting_for_data: "Waiting for data",
  frozen: "Frozen",
  needs_outside_series: "Waiting for an outside comparison",
  not_tested: "Not tested",
};
export const STATE_MEANING: Record<State, string> = {
  listed: "The paper is on the list. Its rules have not been written down yet.",
  rules_written: "The paper's rules are written down. There is no code yet.",
  coded: "The rules are turned into code. The checks are not finished.",
  waiting_for_data: "The rules and the code are finished and frozen. They have not been run on real data yet.",
  frozen: "The rules and the code are frozen and have been tried on real data. The one final run is not released yet.",
  needs_outside_series:
    "The final run is done, but our rebuild alone may not decide this paper: it missed the bar in the paper's own years, or too many early months had to be left out. The rules then ask for a public return series of the same signal, and that comparison has not been made.",
  not_tested: "This paper was not tested and gets no outcome. It stays in the count.",
};
export const REPLICATION_LABEL: Record<Replication, string> = {
  matched: "Matched",
  approximately_matched: "Approximately matched",
  not_matched: "Not matched",
  not_comparable: "Cannot be compared",
  fallback: "Judged on the fallback",
};
export const REPLICATION_MEANING: Record<Replication, string> = {
  matched: "Our rebuild passed the comparison with the number in the paper, for the paper's own years.",
  approximately_matched: "Our rebuild came close to the number in the paper, for the paper's own years, inside the wider of two bands.",
  not_matched: "Our rebuild differs from the number in the paper, for the paper's own years.",
  not_comparable: "The paper gives no number that our rebuild can be divided by.",
  fallback: "Our own rebuild was not used. The paper is judged on returns or signals published by others.",
};
export const KIND_LABEL: Record<Kind, string> = { stock: "Stock picking", market: "Whole market" };
export const WINDOW_LABEL: Record<WindowName, string> = {
  own: "The paper's own years",
  gap: "Gap up to publication",
  post: "After publication",
};
export const CHECK_LABEL: Record<CheckName, string> = {
  truncation: "Cut the data at a date: nothing decided before it changes",
  poison: "Corrupt all data after a date: earlier decisions do not move",
  availability: "Every accounting number enters only once it was available",
  null_world: "On made-up data with no effect, no profit appears",
  lint: "The code has none of the known bad patterns",
  planted_bugs: "Ten look-ahead bugs planted on purpose are all caught",
  real_data_truncation: "The cut-off test repeated on the real data",
  real_data_poison: "The corruption test repeated on the real data",
  real_data_later_years: "The results in the paper's own years stay the same when all later real data is removed",
};
export const COSTS_EXCLUDED =
  "Not included: price impact, short-selling fees, commissions, taxes and financing.";
