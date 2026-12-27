import Link from "next/link";

export function Footer() {
  return (
    <footer className="border-t border-outline bg-surface-container-low py-10 px-gutter-md md:px-page-margin">
      <div
        className="mx-auto flex flex-col md:flex-row items-start md:items-center justify-between gap-gutter-lg"
        style={{ maxWidth: "1360px" }}
      >
        <div className="flex flex-col gap-2">
          <div className="flex items-center gap-2">
            <svg className="w-4 h-4 text-accent shrink-0" viewBox="0 0 24 24" fill="none" aria-hidden="true">
              <path d="M12 2L21 7V17L12 22L3 17V7L12 2Z" stroke="currentColor" strokeWidth="1.75" strokeLinejoin="round" />
              <path d="M12 22V12M12 12L21 7M12 12L3 7" stroke="currentColor" strokeWidth="1.75" strokeLinejoin="round" />
            </svg>
            <span className="font-body text-body-sm text-on-surface">
              Built by{" "}
              <a
                href="https://github.com/cubicreates"
                target="_blank"
                rel="noopener noreferrer"
                className="text-accent hover:underline font-medium"
              >
                Cubicreates
              </a>
            </span>
          </div>
          <span className="font-mono text-mono-sm text-on-surface-variant">
            v1.3.27.12.26 · MIT License · Python 3.11+ Stdlib Core · 14 Capabilities · 1 Bundled MCP
          </span>
        </div>

        <nav aria-label="Footer navigation" className="flex flex-wrap items-center gap-x-6 gap-y-2">
          <Link href="/departments" className="font-label text-label-md text-on-surface-variant hover:text-on-surface">
            Departments
          </Link>
          <Link href="/tutorial" className="font-label text-label-md text-on-surface-variant hover:text-on-surface">
            Tutorial
          </Link>
          <Link href="/security" className="font-label text-label-md text-on-surface-variant hover:text-on-surface">
            Enterprise Security
          </Link>
          <Link href="/#reviews" className="font-label text-label-md text-on-surface-variant hover:text-on-surface">
            Reviews
          </Link>
          <Link href="/api-reference" className="font-label text-label-md text-on-surface-variant hover:text-on-surface">
            API Reference
          </Link>
          <a
            href="https://github.com/cubicreates/HoloCube"
            target="_blank"
            rel="noopener noreferrer"
            className="font-label text-label-md text-on-surface-variant hover:text-on-surface"
          >
            GitHub
          </a>
        </nav>
      </div>
    </footer>
  );
}
