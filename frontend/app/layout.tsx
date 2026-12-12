import type { Metadata } from "next";
import Link from "next/link";
import localFont from "next/font/local";
import { AppHeader } from "../components/AppHeader";
import { Guardian } from "../components/Guardian";
import { origin, source, release } from "../lib/project";
import "./styles.css";
import "./forms.css";
import "./lab.css";
import "./workbench.css";

const serif = localFont({
  src: [
    { path: "./fonts/source-serif-4.woff2", weight: "200 900" },
    { path: "./fonts/serif-italic.woff2", weight: "200 900", style: "italic" },
  ],
  variable: "--serif",
  display: "swap",
});
const sans = localFont({
  src: "./fonts/dm-sans.woff2",
  weight: "100 900",
  variable: "--sans",
  display: "swap",
});
const title = `FinRisk ${release} · Financial analysis and risk review`;
const description =
  "Evidence-grounded financial analysis and risk review for public companies.";
export const metadata: Metadata = {
  metadataBase: new URL(origin),
  title: { default: title, template: "%s · FinRisk" },
  description,
  alternates: { canonical: "/" },
  openGraph: {
    title,
    description,
    type: "website",
    url: "/",
    images: ["/share"],
  },
  twitter: { card: "summary_large_image", images: ["/share"] },
};
// Per-request rendering carries the middleware nonce to the Next bootstrap.
export const dynamic = "force-dynamic";
export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={serif.variable + " " + sans.variable}>
      <body>
        <a className="skip" href="#main">
          Skip to content
        </a>
        <AppHeader />
        <main id="main" tabIndex={-1}>
          {children}
        </main>
        <footer className="colophon">
          <div className="wrap">
            <div className="imprint">
              <div className="wordmark">
                <Guardian size={37} />
                FinRisk
              </div>
              <p>Financial review with filing evidence</p>
              <Link href="/status">FinRisk {release}</Link>
            </div>
            <nav aria-label="Resources">
              <Link href="/analyze">Analyze</Link>
              <Link href="/examples">Examples</Link>
              <Link href="/workbench">Workspace</Link>
              <Link href="/research">Research</Link>
              <Link href="/developers">Developers</Link>
              <Link href="/status">Project status</Link>
            </nav>
            <div className="smallprint">
              <span>Heuristic policy · Uncalibrated risk index</span>
              <span>
                <a href={source + "LICENSE"}>Apache 2.0</a> ·{" "}
                <a href={source + "SECURITY.md"}>Security</a> ·{" "}
                <a href={source + "CONTRIBUTING.md"}>Contribute</a>
              </span>
            </div>
          </div>
        </footer>
      </body>
    </html>
  );
}
