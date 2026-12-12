import type { Metadata } from "next";
import { cookies, headers } from "next/headers";
import localFont from "next/font/local";
import { AppHeader, Footer } from "../components/AppHeader";
import { LanguageProvider } from "../components/Language";
import { origin, release } from "../lib/project";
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
export default async function Layout({
  children,
}: {
  children: React.ReactNode;
}) {
  const choice = (await cookies()).get("finrisk_language")?.value;
  const initial = choice
    ? choice === "zh-CN"
    : !(await headers()).get("accept-language")?.toLowerCase().startsWith("en");
  return (
    <html
      lang={initial ? "zh-CN" : "en"}
      className={serif.variable + " " + sans.variable}
    >
      <body>
        <LanguageProvider initial={initial}>
          <AppHeader />
          <main id="main" tabIndex={-1}>
            {children}
          </main>
          <Footer />
        </LanguageProvider>
      </body>
    </html>
  );
}
