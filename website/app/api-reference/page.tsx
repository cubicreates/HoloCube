import type { Metadata } from "next";
import Link from "next/link";
import { ApiReferenceClient } from "@/components/ApiReferenceClient";

export const metadata: Metadata = {
  title: "API & CLI Reference — Holocube v1.0.25.12.26",
  description:
    "Complete developer CLI, JSON output envelope, and exit-code reference for Holocube v1.0.25.12.26.",
};

export default function ApiReferencePage() {
  return (
    <section className="py-16 md:py-section px-gutter-md md:px-page-margin">
      <div className="mx-auto max-w-5xl">
        <div className="flex flex-col gap-gutter-md mb-12">
          <div className="flex flex-wrap items-center gap-gutter-sm">
            <Link
              href="/"
              className="font-mono text-mono-sm text-on-surface-variant hover:text-accent transition-colors"
            >
              ← Back to Holocube
            </Link>
            <span className="text-outline-variant">/</span>
            <span className="font-mono text-mono-sm text-accent">API &amp; CLI Reference</span>
          </div>

          <h1 className="font-display text-display-lg-mobile md:text-headline-lg text-on-surface">
            Developer API &amp; CLI Reference
          </h1>
          <p className="font-body text-body-lg text-on-surface-variant max-w-3xl">
            Every Holocube command runs on <span className="text-on-surface font-medium">Python 3.11+ standard library only</span> (zero third-party packages), validates strictly against <code className="font-mono text-mono-sm text-accent">core/schemas/cli-contract.json</code>, and emits deterministic JSON with <code className="font-mono text-mono-sm text-accent">--json</code>.
          </p>
        </div>

        <ApiReferenceClient />
      </div>
    </section>
  );
}
