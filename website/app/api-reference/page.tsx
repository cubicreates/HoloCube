import type { Metadata } from "next";
import Link from "next/link";
import { ApiReferenceClient } from "@/components/ApiReferenceClient";

export const metadata: Metadata = {
  title: "API & CLI Reference — Holocube v1.3.27.12.26",
  description:
    "Complete developer CLI, 14-capability broker, JSON output envelope, and exit-code reference for Holocube v1.3.27.12.26.",
};

export default function ApiReferencePage() {
  return (
    <section className="py-14 md:py-20 px-gutter-md md:px-page-margin">
      <div className="mx-auto max-w-5xl">
        <div className="flex flex-col gap-3 mb-12">
          <div className="flex flex-wrap items-center gap-2 font-mono text-mono-sm text-on-surface-variant">
            <Link href="/" className="hover:text-accent transition-colors">
              ← Overview
            </Link>
            <span>/</span>
            <span className="text-accent">API &amp; CLI Reference</span>
          </div>

          <h1 className="font-display text-display-lg-mobile md:text-headline-lg text-on-surface">
            Developer API &amp; CLI Reference (v1.3.27.12.26)
          </h1>
          <p className="font-body text-body-lg text-on-surface-variant max-w-3xl">
            Every Holocube v1.3.27.12.26 command runs on <span className="text-on-surface font-medium">Python 3.11+ standard library only</span> (zero third-party packages), rejects duplicate JSON keys fail-closed, and emits deterministic machine-readable JSON with <code className="font-mono text-mono-sm text-accent">--json</code>.
          </p>
        </div>

        <ApiReferenceClient />
      </div>
    </section>
  );
}
