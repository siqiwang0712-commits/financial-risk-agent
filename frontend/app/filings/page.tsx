import { PageIntro } from "../../components/PageIntro";
import { Filing } from "../../components/Filing";
import { pageInfo } from "../../lib/project";
export const metadata = pageInfo(
  "/filings",
  "Compare current assets and liabilities in 90 cached SEC filings. Check dates, units and sources.",
);
export default function Page() {
  return (
    <div className="wrap content">
      <PageIntro label="Filing audit · Offline cache" title="Check a current ratio">
        Choose one of 90 annual filings. Each read retrieves one cached SEC fact. Three filings also
        have a comparison with the original statement.
      </PageIntro>
      <Filing />
    </div>
  );
}
