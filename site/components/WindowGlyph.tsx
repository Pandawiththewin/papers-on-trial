import type { ByWindow } from "@/lib/contract";

/** Bars stop at this monthly return, so one wild paper does not flatten the rest. */
export const GLYPH_LIMIT = 0.03;
const MIDDLE = 17;
const REACH = 15;

/** Average return in the three windows as three bars, with the publication line before the third. */
export function WindowGlyph({ mean }: { mean: ByWindow<number | null> }) {
  const bar = (value: number | null, x: number, className: string) => {
    if (value === null) return null;
    const size = Math.max(1, (Math.min(Math.abs(value), GLYPH_LIMIT) / GLYPH_LIMIT) * REACH);
    return <rect className={className} x={x} y={value < 0 ? MIDDLE : MIDDLE - size} width="18" height={size} />;
  };
  return (
    <svg className="glyph" viewBox="0 0 88 34" aria-hidden="true">
      {bar(mean.own, 3, "g-own")}
      {bar(mean.gap, 28, "g-gap")}
      {bar(mean.post, 64, "g-post")}
      <path className="zero" d={`M0 ${MIDDLE}H88`} />
      <path className="published" d="M55 0V34" />
    </svg>
  );
}
