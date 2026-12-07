import { privateOrigin } from "../../lib/session";
import { Workspace } from "../../components/Workspace";
import "./workspace.css";
import { pageInfo } from "../../lib/project";
import { Workbench } from "../../components/Workbench";
import { Guardian } from "../../components/Guardian";
export const metadata = pageInfo(
  "/workbench",
  "Inspect a synthetic assessment, including evidence, proposed disposition, assurance checks and decision paths.",
);
export default function Page() {
  if (privateOrigin()) return <Workspace />;
  return (
    <div className="wrap content">
      <header className="intro">
        <div className="eyebrow">Workspace · Public demo</div>
        <h1>Decision workbench</h1>
        <p className="sample">
          <Guardian size={32} />
          This fictional example runs offline. Private uploads are disabled here.
        </p>
        <div className="actions">
          <a href="/filings">Analyze a cached company</a>
          <a href="/developers#workspace">Set up a private workspace</a>
        </div>
      </header>
      <Workbench />
    </div>
  );
}
