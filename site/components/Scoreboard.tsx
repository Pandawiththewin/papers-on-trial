"use client";

import { useState } from "react";
import { EVIDENCE, KINDS, OUTCOMES, type ScoreboardRow } from "@/lib/contract";
import { fixed, names, percent } from "@/lib/format";
import { NO_FILTERS, filterRows, sortRows, type Filters, type Sort, type SortKey } from "@/lib/table";
import { EVIDENCE_LABEL, KIND_LABEL, OUTCOME_LABEL } from "@/lib/words";
import { OutcomeLabel } from "./Outcome";
import { PageLink } from "./PageLink";
import { WindowGlyph } from "./WindowGlyph";

interface Column {
  key: SortKey | null;
  label: string;
  /** Numbers start with the largest, words with the first. */
  numeric?: boolean;
}
const COLUMNS: Column[] = [
  { key: "title", label: "Paper" },
  { key: "outcome", label: "Outcome" },
  { key: null, label: "Own years, gap, after" },
  { key: "own", label: "Return, own years", numeric: true },
  { key: "post", label: "Return after publication", numeric: true },
  { key: "retained", label: "Share kept", numeric: true },
  { key: "sharpe", label: "Sharpe ratio after", numeric: true },
  { key: "year", label: "Published", numeric: true },
  { key: "kind", label: "Kind" },
  { key: "evidence", label: "Evidence level" },
];

function Choice<T extends string>(props: {
  label: string;
  value: T | "";
  options: readonly T[];
  words: Record<T, string>;
  onChange: (value: T | "") => void;
}) {
  return (
    <label>
      {props.label}
      <select value={props.value} onChange={(e) => props.onChange(e.target.value as T | "")}>
        <option value="">All</option>
        {props.options.map((o) => (
          <option key={o} value={o}>
            {props.words[o]}
          </option>
        ))}
      </select>
    </label>
  );
}

export function Scoreboard({ papers, provisional }: { papers: ScoreboardRow[]; provisional: boolean }) {
  const [sort, setSort] = useState<Sort | null>(null);
  const [filters, setFilters] = useState<Filters>(NO_FILTERS);
  // A choice or a column in which all papers are alike says nothing.
  const varied = (key: "kind" | "evidence") => new Set(papers.map((p) => p[key])).size > 1;
  const columns = COLUMNS.filter(({ key }) => key !== "kind" || varied("kind"));
  const rows = sortRows(filterRows(papers, filters), sort);
  const press = ({ key, numeric = false }: Column) =>
    key && setSort({ key, descending: sort?.key === key ? !sort.descending : numeric });

  return (
    <>
      <div className="filters needs-js" role="group" aria-label="Filter the scoreboard">
        <Choice label="Outcome" value={filters.outcome} options={OUTCOMES.filter((o) => papers.some((p) => p.outcome === o))} words={OUTCOME_LABEL} onChange={(outcome) => setFilters({ ...filters, outcome })} />
        {varied("kind") && <Choice label="Kind" value={filters.kind} options={KINDS} words={KIND_LABEL} onChange={(kind) => setFilters({ ...filters, kind })} />}
        {varied("evidence") && <Choice label="Evidence level" value={filters.evidence} options={EVIDENCE} words={EVIDENCE_LABEL} onChange={(evidence) => setFilters({ ...filters, evidence })} />}
        <button type="button" onClick={() => { setFilters(NO_FILTERS); setSort(null); }}>
          Reset table
        </button>
        <p role="status" className="small">
          Showing {rows.length} of {papers.length} papers
        </p>
      </div>
      <div className="scroll" role="region" aria-label="Scoreboard table, scrolls sideways" tabIndex={0}>
        <table className="board">
          <caption className="hidden">One row per paper, with its outcome and its average monthly return before and after publication</caption>
          <thead>
            <tr>
              {columns.map((column) => {
                const active = column.key !== null && sort?.key === column.key;
                return (
                  <th
                    key={column.label}
                    scope="col"
                    className={column.numeric ? "num" : undefined}
                    aria-sort={active ? (sort.descending ? "descending" : "ascending") : undefined}
                  >
                    {column.key ? (
                      <button type="button" className="sort" onClick={() => press(column)}>
                        {column.label}
                        <svg viewBox="0 0 10 16" aria-hidden="true" className="needs-js">
                          <path d="M5 1 9 6.5H1z" className={active && !sort.descending ? "on" : undefined} />
                          <path d="M5 15 1 9.5h8z" className={active && sort.descending ? "on" : undefined} />
                        </svg>
                      </button>
                    ) : (
                      <span>{column.label}</span>
                    )}
                  </th>
                );
              })}
            </tr>
          </thead>
          <tbody>
            {rows.map((p) => (
              <tr key={p.id}>
                <th scope="row">
                  <PageLink href={`/papers/${p.id}/`}>
                    {p.title}
                  </PageLink>
                  <span className="tags">{names(p.authors)}</span>
                </th>
                <td>
                  <OutcomeLabel outcome={p.outcome} tags={p.tags} provisional={provisional} />
                </td>
                <td>
                  <WindowGlyph mean={p.mean} />
                  <span className="hidden">
                    {percent(p.mean.own)}, {percent(p.mean.gap)}, {percent(p.mean.post)}
                  </span>
                </td>
                <td className="num">{percent(p.mean.own)}</td>
                <td className="num">{percent(p.mean.post)}</td>
                <td className="num">{percent(p.retained, 0)}</td>
                <td className="num">{fixed(p.sharpe_post)}</td>
                <td className="num">{p.year}</td>
                {varied("kind") && <td>{KIND_LABEL[p.kind]}</td>}
                <td>{EVIDENCE_LABEL[p.evidence]}</td>
              </tr>
            ))}
            {rows.length === 0 && (
              <tr>
                <td colSpan={columns.length}>No paper fits the filters. Set one of them back to All.</td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
      <noscript>
        <style>{".needs-js{display:none}"}</style>
      </noscript>
    </>
  );
}
