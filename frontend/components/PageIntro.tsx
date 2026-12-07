import type { ReactNode } from "react";
export function PageIntro({
  label,
  title,
  children,
}: {
  label: string;
  title: string;
  children: ReactNode;
}) {
  return (
    <header className="intro">
      <div className="eyebrow">{label}</div>
      <h1>{title}</h1>
      <p className="lead">{children}</p>
    </header>
  );
}
