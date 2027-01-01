
import { PageLink } from "@/components/PageLink";

export const metadata = { title: "Page not found" };

export default function NotFound() {
  return (
    <div className="wrap prose">
      <h1>This page does not exist</h1>
      <p>
        Every paper is listed on the <PageLink href="/#scoreboard">scoreboard</PageLink>.
      </p>
    </div>
  );
}
