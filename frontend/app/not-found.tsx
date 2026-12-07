import Link from "next/link";
import { Guardian } from "../components/Guardian";
export const metadata = { title: "Page unavailable", robots: { index: false } };
export default function Missing() {
  return (
    <div className="wrap section">
      <Guardian size={54} />
      <h1>Page not found</h1>
      <p>
        The address may have changed. The <Link href="/lab">research lab</Link> and{" "}
        <Link href="/filings">filing audit</Link> have their own pages now.
      </p>
      <Link href="/">Return to FinRisk</Link>
    </div>
  );
}
