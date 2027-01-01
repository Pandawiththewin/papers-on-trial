import type { AnchorHTMLAttributes } from "react";

/**
 * A plain link to a page of this site, with the folder the site is served from in front.
 * Every page is a finished file, so Next's own link, which loads page data ahead, is not needed.
 */
export function PageLink({ href, ...rest }: AnchorHTMLAttributes<HTMLAnchorElement> & { href: `/${string}` }) {
  return <a href={`${process.env.SITE_BASE_PATH ?? ""}${href}`} {...rest} />;
}
