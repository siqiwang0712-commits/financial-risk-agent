"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useRef, useState } from "react";
import { Guardian } from "./Guardian";
import { routes, code } from "../lib/project";

export function AppHeader() {
  const path = usePathname(),
    [open, setOpen] = useState(false);
  const trigger = useRef<HTMLButtonElement>(null);
  const items = Object.entries(routes).filter(([href]) => href !== "/");
  return (
    <header
      className="mast"
      onKeyDown={(e) => {
        if (e.key === "Escape" && open) {
          setOpen(false);
          trigger.current?.focus();
        }
      }}
    >
      <div className="wrap mastInner">
        <Link className="wordmark" href="/" onClick={() => setOpen(false)}>
          <Guardian size={43} named />
          FinRisk
        </Link>
        <button
          className="menu"
          ref={trigger}
          aria-controls="navigation"
          aria-expanded={open}
          onClick={() => setOpen(!open)}
        >
          {open ? "Close" : "Menu"}
        </button>
        <nav id="navigation" aria-label="Main" className={open ? "shown" : ""}>
          {items.map(([href, name]) => (
            <Link
              key={href}
              href={href}
              onClick={() => setOpen(false)}
              className={
                ["/status", "/certificates", "/benchmark"].includes(href) ? "secondary" : ""
              }
              aria-current={path === href ? "page" : undefined}
            >
              {name}
            </Link>
          ))}
          <a href={code} className="git">
            GitHub
          </a>
        </nav>
      </div>
    </header>
  );
}
