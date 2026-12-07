import { Lab } from "../../components/Lab";
import { pageInfo } from "../../lib/project";
import { PageIntro } from "../../components/PageIntro";
export const metadata = pageInfo(
  "/lab",
  "Change error dependence, fees and coverage to see which decisions remain feasible.",
);
export default function Page() {
  return (
    <div className="wrap content">
      <PageIntro label="Research lab" title="Evidence experiments">
        Compare the cost of checking two sources, remove a shared filing or test a risk limit.
      </PageIntro>
      <Lab />
    </div>
  );
}
