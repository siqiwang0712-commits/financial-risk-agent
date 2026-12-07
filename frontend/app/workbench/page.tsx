import { pageInfo } from "../../lib/project";
import { Workbench } from "../../components/Workbench";
import { Guardian } from "../../components/Guardian";
export const metadata = pageInfo(
  "/workbench",
  "Inspect a synthetic assessment, including evidence, proposed disposition, assurance checks and decision paths.",
);
export default function Page() {
  return (
    <div className="wrap content">
      <header className="intro">
        <div className="eyebrow">Workbench · Offline example</div>
        <h1>Decision workbench</h1>
        <p className="sample">
          <Guardian size={32} />
          This saved run uses a fictional company. The figures come from the v0.4.2 pipeline.
        </p>
      </header>
      <Workbench />
    </div>
  );
}
