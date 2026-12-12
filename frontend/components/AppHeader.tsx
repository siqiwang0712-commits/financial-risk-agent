"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Guardian } from "./Guardian";
import { useLanguage } from "./Language";
import { code, release, source } from "../lib/project";

export function AppHeader() {
  const path = usePathname(),
    { t, toggle } = useLanguage();
  return (
    <>
      <a className="skip" href="#main">
        {t("跳到正文", "Skip to content")}
      </a>
      <header className="mast">
        <div className="wrap mastInner">
          <Link className="wordmark" href="/">
            <Guardian size={38} />
            FinRisk
          </Link>
          <nav className="primaryNav" aria-label={t("主导航", "Main")}>
            {[
              ["/analyze", t("查公司", "Analyze")],
              ["/examples", t("看样例", "Examples")],
              ["/help", t("帮助", "Help")],
            ].map(([href, label]) => (
              <Link
                key={href}
                href={href}
                aria-current={path === href ? "page" : undefined}
              >
                {label}
              </Link>
            ))}
          </nav>
          <button className="langChoice" onClick={toggle}>
            {t("English", "简体中文")}
          </button>
        </div>
      </header>
    </>
  );
}

export function Footer() {
  const { t } = useLanguage();
  return (
    <footer className="siteFooter">
      <div className="wrap">
        <span>
          FinRisk {release}　
          {t(
            "仅供财报复核，不构成投资建议",
            "For financial review only. No investment advice.",
          )}
        </span>
        <nav aria-label={t("更多资源", "Resources")}>
          <a href={source + "docs/WORKSPACE.md"}>
            {t("私有部署", "Private workspace")}
          </a>
          <Link href="/research">{t("研究", "Research")}</Link>
          <Link href="/developers">{t("开发文档", "Developers")}</Link>
          <a href={code}>GitHub</a>
          <a href={source + "SECURITY.md"}>{t("安全", "Security")}</a>
        </nav>
      </div>
    </footer>
  );
}
