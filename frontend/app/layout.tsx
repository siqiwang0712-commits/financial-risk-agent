import type { Metadata } from "next";
import Link from "next/link";
import localFont from "next/font/local";
import { AppHeader } from "../components/AppHeader";
import { Guardian } from "../components/Guardian";
import { origin, source, routes } from "../lib/project";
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
const title = "FinRisk · Evidence-Constrained Decision Intelligence";
const description =
  "Study how shared errors affect decision costs, audit cached SEC filings and trace a policy decision back to its evidence.";
export const metadata: Metadata = {
  metadataBase: new URL(origin),
  title: { default: title, template: "%s · FinRisk" },
  description,
  alternates: { canonical: "/" },
  openGraph: { title, description, type: "website", url: "/", images: ["/share"] },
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
              <p>Evidence-Constrained Decision Intelligence</p>
              <Link href="/status">v0.5 Research Preview · Level 1</Link>
            </div>
            <nav aria-label="All pages">
              {Object.entries(routes).map(([path, name]) => (
                <Link key={path} href={path}>
                  {name}
                </Link>
              ))}
            </nav>
            <div className="smallprint">
              <span>Stable runtime v0.4.2 · Heuristic policy · Uncalibrated</span>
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
