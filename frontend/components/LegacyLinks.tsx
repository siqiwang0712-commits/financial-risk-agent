"use client";
import { useEffect } from "react";
import { useRouter } from "next/navigation";
const aliases: Record<string, string> = {
  "#lab": "/lab",
  "#filings": "/filings",
  "#case": "/workbench",
  "#bench": "/benchmark",
  "#research": "/research",
  "#developers": "/developers",
  "#independent": "/status",
  "#certificates": "/certificates",
  "#controls": "/status",
};
export function LegacyLinks() {
  const router = useRouter();
  useEffect(() => {
    const redirect = () => {
      const path = aliases[location.hash];
      if (path) router.replace(path + location.search);
    };
    redirect();
    window.addEventListener("hashchange", redirect);
    return () => window.removeEventListener("hashchange", redirect);
  }, [router]);
  return null;
}
