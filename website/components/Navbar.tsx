"use client";

import Link from "next/link";
import { useState } from "react";

export function Navbar() {
  const [menuOpen, setMenuOpen] = useState(false);

  return (
    <header className="sticky top-0 z-40 w-full bg-surface/90 backdrop-blur-md border-b border-outline">
      <div
        className="mx-auto px-gutter-md md:px-page-margin h-16 flex items-center justify-between gap-gutter-sm"
        style={{ maxWidth: "1440px" }}
      >
        <Link
          href="/"
          onClick={() => setMenuOpen(false)}
          className="flex items-center gap-gutter-sm min-w-0 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent rounded-sm"
        >
          <svg className="w-6 h-6 text-accent shrink-0" viewBox="0 0 24 24" fill="none" aria-hidden="true">
            <path
              d="M12 2L21 7V17L12 22L3 17V7L12 2Z"
              stroke="currentColor"
              strokeWidth="1.75"
              strokeLinejoin="round"
            />
            <path
              d="M12 22V12M12 12L21 7M12 12L3 7"
              stroke="currentColor"
              strokeWidth="1.75"
              strokeLinejoin="round"
            />
          </svg>
          <span className="font-headline text-title-lg text-on-surface tracking-tight">Holocube</span>
          <span
            role="status"
            className="hidden sm:inline-flex items-center px-2.5 py-0.5 rounded-full bg-surface-container border border-outline font-mono text-mono-sm text-on-surface-variant"
          >
            v1.1.27.12.26
          </span>
        </Link>

        <nav aria-label="Primary navigation" className="hidden md:flex items-center gap-gutter-xl">
          <Link
            href="/#install"
            className="font-label text-label-lg text-on-surface-variant hover:text-on-surface transition-colors duration-state-change ease-state-change"
          >
            Install
          </Link>
          <Link
            href="/tutorial"
            className="font-label text-label-lg text-on-surface-variant hover:text-on-surface transition-colors duration-state-change ease-state-change"
          >
            Tutorial
          </Link>
          <Link
            href="/#features"
            className="font-label text-label-lg text-on-surface-variant hover:text-on-surface transition-colors duration-state-change ease-state-change"
          >
            Architecture
          </Link>
          <Link
            href="/api-reference"
            className="font-label text-label-lg text-accent hover:text-on-surface transition-colors duration-state-change ease-state-change"
          >
            API Reference
          </Link>
        </nav>

        <div className="flex items-center gap-gutter-sm md:gap-gutter-md">
          <span className="hidden lg:inline-flex font-mono text-mono-sm text-on-surface-variant">
            MIT Open Source
          </span>
          <a
            href="https://github.com/cubicreates/HoloCube"
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center justify-center gap-gutter-xs px-3 py-2 rounded bg-surface-container text-on-surface font-label text-label-md sm:text-label-lg border border-outline hover:border-outline-variant hover:bg-surface-container-high focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent transition-colors duration-state-change ease-state-change"
          >
            <svg className="w-4 h-4 text-on-surface shrink-0" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
              <path
                fillRule="evenodd"
                clipRule="evenodd"
                d="M12 2C6.477 2 2 6.484 2 12.017c0 4.425 2.865 8.18 6.839 9.504.5.092.682-.217.682-.483 0-.237-.008-.868-.013-1.703-2.782.605-3.369-1.343-3.369-1.343-.454-1.158-1.11-1.466-1.11-1.466-.908-.62.069-.608.069-.608 1.003.07 1.53 1.032 1.53 1.032.892 1.53 2.341 1.088 2.91.832.092-.647.35-1.088.636-1.338-2.22-.253-4.555-1.113-4.555-4.951 0-1.093.39-1.988 1.029-2.688-.103-.253-.446-1.272.098-2.65 0 0 .84-.27 2.75 1.026A9.564 9.564 0 0112 6.844c.85.004 1.705.115 2.504.337 1.909-1.296 2.747-1.027 2.747-1.027.546 1.379.202 2.398.1 2.651.64.7 1.028 1.595 1.028 2.688 0 3.848-2.339 4.695-4.566 4.943.359.309.678.92.678 1.855 0 1.338-.012 2.419-.012 2.747 0 .268.18.58.688.482A10.019 10.019 0 0022 12.017C22 6.484 17.522 2 12 2z"
              />
            </svg>
            <span>GitHub</span>
          </a>

          {/* Mobile Hamburger Button */}
          <button
            type="button"
            aria-label={menuOpen ? "Close navigation menu" : "Open navigation menu"}
            aria-expanded={menuOpen}
            onClick={() => setMenuOpen((prev) => !prev)}
            className="md:hidden inline-flex items-center justify-center w-10 h-10 rounded bg-surface-container border border-outline text-on-surface hover:border-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent transition-colors"
          >
            <svg className="w-5 h-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
              {menuOpen ? (
                <path d="M18 6L6 18M6 6l12 12" strokeLinecap="round" strokeLinejoin="round" />
              ) : (
                <path d="M4 6h16M4 12h16M4 18h16" strokeLinecap="round" strokeLinejoin="round" />
              )}
            </svg>
          </button>
        </div>
      </div>

      {/* Mobile Navigation Drawer */}
      {menuOpen && (
        <nav
          aria-label="Mobile navigation"
          className="md:hidden border-t border-outline bg-surface-container-low px-gutter-md py-gutter-md flex flex-col gap-gutter-sm"
        >
          <Link
            href="/#install"
            onClick={() => setMenuOpen(false)}
            className="px-3 py-2.5 rounded-sm font-label text-label-lg text-on-surface hover:bg-surface-container transition-colors"
          >
            Install
          </Link>
          <Link
            href="/tutorial"
            onClick={() => setMenuOpen(false)}
            className="px-3 py-2.5 rounded-sm font-label text-label-lg text-on-surface hover:bg-surface-container transition-colors"
          >
            Line-by-Line Tutorial
          </Link>
          <Link
            href="/#features"
            onClick={() => setMenuOpen(false)}
            className="px-3 py-2.5 rounded-sm font-label text-label-lg text-on-surface hover:bg-surface-container transition-colors"
          >
            Architecture
          </Link>
          <Link
            href="/api-reference"
            onClick={() => setMenuOpen(false)}
            className="px-3 py-2.5 rounded-sm font-label text-label-lg text-accent hover:bg-surface-container transition-colors"
          >
            API Reference
          </Link>
          <div className="pt-2 mt-1 border-t border-outline flex items-center justify-between px-3">
            <span className="font-mono text-mono-sm text-on-surface-variant">v1.1.27.12.26</span>
            <span className="font-mono text-mono-sm text-on-surface-variant">MIT Open Source</span>
          </div>
        </nav>
      )}
    </header>
  );
}
