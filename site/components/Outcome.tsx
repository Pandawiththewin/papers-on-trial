import type { Outcome, Tag } from "@/lib/contract";
import { OUTCOME_LABEL, TAG_LABEL } from "@/lib/words";

/** A shape per outcome, always next to its name, so nothing rests on colour. */
const SHAPE: Record<Outcome, React.ReactNode> = {
  still_works: <circle cx="8" cy="8" r="7" fill="currentColor" />,
  faded: (
    <>
      <circle cx="8" cy="8" r="6.25" fill="none" stroke="currentColor" strokeWidth="1.5" />
      <path d="M8 1.75a6.25 6.25 0 0 0 0 12.5z" fill="currentColor" />
    </>
  ),
  never_worked: <path d="m2.5 2.5 11 11m0-11-11 11" stroke="currentColor" strokeWidth="2.5" />,
  no_profit_after_costs: (
    <>
      <circle cx="8" cy="8" r="6.25" fill="none" stroke="currentColor" strokeWidth="1.5" />
      <path d="M4 8h8" stroke="currentColor" strokeWidth="2.5" />
    </>
  ),
  too_early: <circle cx="8" cy="8" r="6.25" fill="none" stroke="currentColor" strokeWidth="1.75" strokeDasharray="2.9 2" />,
};

export function OutcomeLabel({ outcome, tags = [], provisional = false }: { outcome: Outcome; tags?: Tag[]; provisional?: boolean }) {
  const words = [...tags.map((t) => TAG_LABEL[t]), ...(provisional ? ["provisional"] : [])];
  return (
    <span className="outcome">
      <svg viewBox="0 0 16 16" aria-hidden="true">
        {SHAPE[outcome]}
      </svg>
      <span>
        {OUTCOME_LABEL[outcome]}
        {words.length > 0 && <span className="tags"> {words.join(", ")}</span>}
      </span>
    </span>
  );
}
