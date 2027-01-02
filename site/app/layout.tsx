import type { Metadata } from "next";
import type { ReactNode } from "react";
import { PageLink } from "@/components/PageLink";
import { dayName, monthName } from "@/lib/format";
import { siteData } from "@/lib/load";
import { demoNotice, wrdsLine } from "@/lib/notices";
import { REPOSITORY } from "@/lib/words";
import "./globals.css";

const { board, cards, unfinished } = siteData();
const files = [board, ...cards.values(), ...unfinished.values()];
const notice = demoNotice(files);
const wrds = wrdsLine(files);

const name = notice ? "Papers on Trial (demo data)" : "Papers on Trial";
export const metadata: Metadata = {
  title: { default: name, template: `%s | ${name}` },
  description:
    `${board.totals.planned} published strategies that trade whole markets, turned into code and tested on the paper's own years and on the years after publication, before trading costs.`,
  robots: notice ? { index: false } : undefined,
};

export default function Layout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>
        <a className="skip" href="#main">
          Skip to the content
        </a>
        {notice && (
          <div className="demo" role="note" aria-label="Demo data notice">
            <p className="wrap">{notice}</p>
          </div>
        )}
        <header className="wrap masthead">
          <PageLink className="wordmark" href="/">
            <svg viewBox="0 0 32 32" aria-hidden="true">
              <path d="M2 25 14 9h4l12 6" fill="none" stroke="currentColor" strokeWidth="3" />
              <path d="M16 2v28" stroke="var(--line)" strokeWidth="3" />
            </svg>
            Papers on Trial
          </PageLink>
          <nav aria-label="Main">
            <ul>
              <li><PageLink href="/#scoreboard">Scoreboard</PageLink></li>
              <li><PageLink href="/method/">Method</PageLink></li>
              <li><PageLink href="/limits/">Limits</PageLink></li>
              <li><PageLink href="/guide/">Guide</PageLink></li>
            </ul>
          </nav>
        </header>
        <main id="main">{children}</main>
        <footer className="site wrap">
          <div>
            <ul>
              <li>Built with AI assistance (Claude)</li>
              <li>Research, not investment advice. The project places no trades</li>
              <li>Code GPL-2.0, text CC BY 4.0</li>
              <li><a href={REPOSITORY}>Repository on GitHub</a></li>
            </ul>
            <p className="small">
              Rules version: {board.protocol_version}. Data through {monthName(board.data_through)}.
              {board.as_of && ` Results as of ${dayName(board.as_of)}.`}
            </p>
            {wrds && <p className="small wrds">{wrds}</p>}
          </div>
        </footer>
      </body>
    </html>
  );
}
