import { pageInfo } from "../../lib/project";
import { Online } from "../../components/Online";
export const metadata = pageInfo(
  "/analyze",
  "Review a public company's annual SEC filing.",
);
export default function Analyze() {
  return <Online />;
}
