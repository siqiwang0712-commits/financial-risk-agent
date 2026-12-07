import { pageInfo } from "../../lib/project";
import { Online } from "../../components/Online";
export const metadata = pageInfo(
  "/examples",
  "Read a financial review with original SEC evidence and download its certificate.",
);
export default function Examples() {
  return <Online sample />;
}
