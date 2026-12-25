import Link from "next/link";

export function Footer() {
  return (
    <footer className="border-t border-outline bg-surface-container-low py-12 px-gutter-md md:px-page-margin">
      <div
        className="mx-auto flex flex-col md:flex-row items-start md:items-center justify-between gap-gutter-lg"
        style={{ maxWidth: "1440px" }}
      >
        <div className="flex flex-col gap-gutter-sm">
          <div className="flex items-center gap-gutter-sm">
            <svg className="w-5 h-5 text-accent shrink-0" viewBox="0 0 24 24" fill="none" aria-hidden="true">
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
            <span className="font-body text-body-md text-on-surface">
              Made by{" "}
              <a
                href="https://github.com/cubicreates"
                target="_blank"
                rel="noopener noreferrer"
                className="text-accent hover:underline font-medium"
              >
                Cubicreates
              </a>{" "}
              <span className="font-mono text-mono-sm text-on-surface-variant">(@cubicreates)</span>
            </span>
          </div>
          <span className="inline-flex items-center px-3 py-1 rounded-full bg-surface-container border border-outline font-mono text-mono-sm text-on-surface-variant w-fit">
            Version 1.0.25.12.26 · MIT License · Python 3.11+ Zero Dependencies
          </span>
        </div>

        <nav aria-label="Footer navigation" className="flex flex-wrap items-center gap-x-gutter-lg gap-y-gutter-sm">
          <a
            href="https://github.com/cubicreates/HoloCube"
            target="_blank"
            rel="noopener noreferrer"
            className="font-label text-label-lg text-on-surface-variant hover:text-on-surface transition-colors duration-state-change ease-state-change"
          >
            GitHub Repo
          </a>
          <a
            href="https://github.com/cubicreates"
            target="_blank"
            rel="noopener noreferrer"
            className="font-label text-label-lg text-on-surface-variant hover:text-on-surface transition-colors duration-state-change ease-state-change"
          >
            Cubicreates
          </a>
          <a
            href="https://github.com/cubicreates/HoloCube/blob/main/docs/START-HERE.md"
            target="_blank"
            rel="noopener noreferrer"
            className="font-label text-label-lg text-on-surface-variant hover:text-on-surface transition-colors duration-state-change ease-state-change"
          >
            5-Min Start Guide
          </a>
          <Link
            href="/api-reference"
            className="font-label text-label-lg text-on-surface-variant hover:text-on-surface transition-colors duration-state-change ease-state-change"
          >
            API &amp; CLI Reference
          </Link>
          <a
            href="https://github.com/cubicreates/HoloCube/blob/main/SECURITY.md"
            target="_blank"
            rel="noopener noreferrer"
            className="font-label text-label-lg text-on-surface-variant hover:text-on-surface transition-colors duration-state-change ease-state-change"
          >
            Security Policy
          </a>
          <a
            href="https://github.com/cubicreates/HoloCube/blob/main/CHANGELOG.md"
            target="_blank"
            rel="noopener noreferrer"
            className="font-label text-label-lg text-on-surface-variant hover:text-on-surface transition-colors duration-state-change ease-state-change"
          >
            Changelog
          </a>
        </nav>
      </div>
    </footer>
  );
}
