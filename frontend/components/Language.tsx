"use client";
import { createContext, useContext, useState, ReactNode } from "react";
const Language = createContext({ zh: true, toggle: () => {} });
export function LanguageProvider({
  initial,
  children,
}: {
  initial: boolean;
  children: ReactNode;
}) {
  const [zh, set] = useState(initial);
  function toggle() {
    const lang = zh ? "en" : "zh-CN";
    document.cookie =
      "finrisk_language=" + lang + "; Path=/; SameSite=Lax; Max-Age=31536000";
    document.documentElement.lang = lang;
    set(!zh);
  }
  return (
    <Language.Provider value={{ zh, toggle }}>{children}</Language.Provider>
  );
}
export function useLanguage() {
  const { zh, toggle } = useContext(Language);
  return { zh, toggle, t: (cn: string, en: string) => (zh ? cn : en) };
}
