import type { Header } from "./contract.ts";

export const DEMO_NOTICE = "Demo data. These numbers are made up to build the site. No result has been computed yet.";
export const WRDS_LINE =
  "Wharton Research Data Services (WRDS) was used in preparing Papers on Trial. This service and the data available thereon constitute valuable intellectual property and trade secrets of WRDS and/or its third-party suppliers.";

/** Both depend on the data alone. One made-up file is enough to mark the whole site. */
export const demoNotice = (files: Iterable<Pick<Header, "fake">>) => ([...files].some((f) => f.fake) ? DEMO_NOTICE : null);
export const wrdsLine = (files: Iterable<Pick<Header, "uses_wrds">>) =>
  [...files].some((f) => f.uses_wrds) ? WRDS_LINE : null;
