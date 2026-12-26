"use client";

import { useState } from "react";
import { CopyButton } from "./CopyButton";

type TabId = "antigravity" | "claude" | "codex" | "zip" | "cli";

const TABS: { id: TabId; label: string }[] = [
  { id: "antigravity", label: "Antigravity 2.0 (No CLI)" },
  { id: "claude", label: "Claude Code" },
  { id: "codex", label: "OpenAI Codex" },
  { id: "zip", label: "Direct ZIP (No Git)" },
  { id: "cli", label: "CLI" },
];

export function InstallTabs() {
  const [active, setActive] = useState<TabId>("antigravity");

  return (
    <div className="flex flex-col gap-gutter-lg">
      <div className="flex justify-center w-full">
        <div
          role="tablist"
          aria-label="Installation methods"
          className="inline-flex flex-wrap items-center justify-center gap-gutter-xs p-1.5 rounded bg-surface-container border border-outline w-full sm:w-auto"
        >
          {TABS.map((tab) => {
            const isSelected = active === tab.id;
            return (
              <button
                key={tab.id}
                role="tab"
                type="button"
                aria-selected={isSelected}
                onClick={() => setActive(tab.id)}
                className={`px-3 sm:px-gutter-md py-2 rounded-sm font-label text-label-md sm:text-label-lg border transition-colors duration-state-change ease-state-change ${
                  isSelected
                    ? "bg-surface-container-high text-on-surface border-outline-variant"
                    : "bg-transparent text-on-surface-variant border-transparent hover:text-on-surface"
                }`}
              >
                {tab.label}
              </button>
            );
          })}
        </div>
      </div>

      {active === "antigravity" && (
        <div role="tabpanel" className="flex flex-col gap-gutter-lg p-gutter-lg md:p-gutter-xl rounded-md bg-surface-container border border-outline">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-gutter-md">
            <div className="flex flex-col gap-gutter-sm p-gutter-md rounded bg-surface border border-outline">
              <span className="font-mono text-mono-sm text-accent">STEP 01</span>
              <h3 className="font-title text-title-lg text-on-surface">Open Plugins</h3>
              <p className="font-body text-body-md text-on-surface-variant">
                Type{" "}
                <code className="font-mono text-mono-sm text-on-surface bg-surface-container px-1.5 py-0.5 rounded-sm border border-outline">
                  /plugin
                </code>{" "}
                in chat (or open the Plugins sidebar).
              </p>
            </div>
            <div className="flex flex-col justify-between gap-gutter-sm p-gutter-md rounded bg-surface border border-outline">
              <div className="flex flex-col gap-gutter-sm">
                <span className="font-mono text-mono-sm text-accent">STEP 02</span>
                <h3 className="font-title text-title-lg text-on-surface">Paste Repository Link</h3>
                <p className="font-body text-body-sm text-on-surface-variant">
                  Paste the GitHub URL into the plugin installer:
                </p>
              </div>
              <div className="flex items-center justify-between gap-gutter-sm p-2 rounded-sm bg-surface-container border border-outline min-w-0">
                <code className="font-mono text-mono-sm text-on-surface truncate min-w-0">
                  https://github.com/cubicreates/HoloCube
                </code>
                <CopyButton text="https://github.com/cubicreates/HoloCube" compact />
              </div>
            </div>
            <div className="flex flex-col gap-gutter-sm p-gutter-md rounded bg-surface border border-outline">
              <span className="font-mono text-mono-sm text-accent">STEP 03</span>
              <h3 className="font-title text-title-lg text-on-surface">Click Starter Button</h3>
              <p className="font-body text-body-md text-on-surface-variant">
                Click the built-in starter button:{" "}
                <span className="text-on-surface font-medium">
                  &quot;I&apos;m new to Holocube — walk me through my first project step by step&quot;
                </span>
              </p>
            </div>
          </div>

          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-gutter-md px-gutter-md py-3 rounded bg-surface border border-outline">
            <div className="flex items-center gap-gutter-sm overflow-x-auto">
              <span className="font-mono text-mono-sm text-on-surface-variant shrink-0">CLI One-Liner:</span>
              <code className="font-mono text-mono-md text-accent whitespace-nowrap">
                agy plugin install https://github.com/cubicreates/HoloCube
              </code>
            </div>
            <CopyButton text="agy plugin install https://github.com/cubicreates/HoloCube" compact />
          </div>
        </div>
      )}

      {active === "claude" && (
        <div role="tabpanel" className="flex flex-col gap-gutter-lg p-gutter-lg md:p-gutter-xl rounded-md bg-surface-container border border-outline">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-gutter-md">
            <div className="flex flex-col justify-between gap-gutter-sm p-gutter-md rounded bg-surface border border-outline">
              <div className="flex flex-col gap-gutter-sm">
                <span className="font-mono text-mono-sm text-accent">STEP 01</span>
                <h3 className="font-title text-title-lg text-on-surface">Add Marketplace</h3>
                <p className="font-body text-body-sm text-on-surface-variant">Run inside Claude Code chat or CLI:</p>
              </div>
              <div className="flex items-center justify-between gap-gutter-sm p-2 rounded-sm bg-surface-container border border-outline min-w-0">
                <code className="font-mono text-mono-sm text-on-surface truncate min-w-0">
                  /plugin marketplace add cubicreates/HoloCube
                </code>
                <CopyButton text="/plugin marketplace add cubicreates/HoloCube" compact />
              </div>
            </div>
            <div className="flex flex-col justify-between gap-gutter-sm p-gutter-md rounded bg-surface border border-outline">
              <div className="flex flex-col gap-gutter-sm">
                <span className="font-mono text-mono-sm text-accent">STEP 02</span>
                <h3 className="font-title text-title-lg text-on-surface">Install Plugin</h3>
                <p className="font-body text-body-sm text-on-surface-variant">Install Holocube from the marketplace:</p>
              </div>
              <div className="flex items-center justify-between gap-gutter-sm p-2 rounded-sm bg-surface-container border border-outline min-w-0">
                <code className="font-mono text-mono-sm text-on-surface truncate min-w-0">
                  /plugin install holocube@holocube-marketplace
                </code>
                <CopyButton text="/plugin install holocube@holocube-marketplace" compact />
              </div>
            </div>
            <div className="flex flex-col gap-gutter-sm p-gutter-md rounded bg-surface border border-outline">
              <span className="font-mono text-mono-sm text-accent">STEP 03</span>
              <h3 className="font-title text-title-lg text-on-surface">Start a New Session</h3>
              <p className="font-body text-body-md text-on-surface-variant">
                Holocube&apos;s zero-fork <code className="font-mono text-mono-sm text-on-surface">SessionStart</code> hook auto-loads the Tier-0 router.
              </p>
            </div>
          </div>
        </div>
      )}

      {active === "codex" && (
        <div role="tabpanel" className="flex flex-col gap-gutter-lg p-gutter-lg md:p-gutter-xl rounded-md bg-surface-container border border-outline">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-gutter-md">
            <div className="flex flex-col gap-gutter-sm p-gutter-md rounded bg-surface border border-outline">
              <span className="font-mono text-mono-sm text-accent">STEP 01</span>
              <h3 className="font-title text-title-lg text-on-surface">Open Codex Plugins</h3>
              <p className="font-body text-body-md text-on-surface-variant">
                In Codex App click <span className="text-on-surface font-medium">Plugins</span> in the sidebar (or run{" "}
                <code className="font-mono text-mono-sm text-on-surface">/plugins</code> in Codex CLI).
              </p>
            </div>
            <div className="flex flex-col justify-between gap-gutter-sm p-gutter-md rounded bg-surface border border-outline">
              <div className="flex flex-col gap-gutter-sm">
                <span className="font-mono text-mono-sm text-accent">STEP 02</span>
                <h3 className="font-title text-title-lg text-on-surface">Add Holocube Repo</h3>
                <p className="font-body text-body-sm text-on-surface-variant">Reads .codex-plugin/plugin.json automatically:</p>
              </div>
              <div className="flex items-center justify-between gap-gutter-sm p-2 rounded-sm bg-surface-container border border-outline min-w-0">
                <code className="font-mono text-mono-sm text-on-surface truncate min-w-0">
                  https://github.com/cubicreates/HoloCube
                </code>
                <CopyButton text="https://github.com/cubicreates/HoloCube" compact />
              </div>
            </div>
            <div className="flex flex-col gap-gutter-sm p-gutter-md rounded bg-surface border border-outline">
              <span className="font-mono text-mono-sm text-accent">STEP 03</span>
              <h3 className="font-title text-title-lg text-on-surface">Start Building</h3>
              <p className="font-body text-body-md text-on-surface-variant">
                Start a fresh chat and say:{" "}
                <span className="text-on-surface font-medium">&quot;I&apos;m new to Holocube — guide me!&quot;</span>
              </p>
            </div>
          </div>
        </div>
      )}

      {active === "zip" && (
        <div role="tabpanel" className="flex flex-col gap-gutter-lg p-gutter-lg md:p-gutter-xl rounded-md bg-surface-container border border-outline">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-gutter-md">
            <div className="flex flex-col gap-gutter-sm p-gutter-md rounded bg-surface border border-outline">
              <span className="font-mono text-mono-sm text-accent">STEP 01</span>
              <h3 className="font-title text-title-lg text-on-surface">Download Release ZIP</h3>
              <p className="font-body text-body-md text-on-surface-variant">
                Download directly from{" "}
                <a
                  href="https://github.com/cubicreates/HoloCube"
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-accent hover:underline"
                >
                  cubicreates/HoloCube
                </a>{" "}
                (Code → Download ZIP or Releases) — no Git required.
              </p>
            </div>
            <div className="flex flex-col gap-gutter-sm p-gutter-md rounded bg-surface border border-outline">
              <span className="font-mono text-mono-sm text-accent">STEP 02</span>
              <h3 className="font-title text-title-lg text-on-surface">Extract Locally</h3>
              <p className="font-body text-body-md text-on-surface-variant">
                Unzip anywhere and point your IDE&apos;s <span className="text-on-surface font-medium">Plugins → Install from local folder</span> at it. Zero pip/npm installs needed.
              </p>
            </div>
            <div className="flex flex-col gap-gutter-sm p-gutter-md rounded bg-surface border border-outline">
              <span className="font-mono text-mono-sm text-accent">STEP 03</span>
              <h3 className="font-title text-title-lg text-on-surface">Run in Any AI Sidebar</h3>
              <p className="font-body text-body-md text-on-surface-variant">
                Tell your AI sidebar:{" "}
                <span className="text-on-surface font-medium">&quot;Read docs/START-HERE.md and set up Holocube in this folder.&quot;</span>
              </p>
            </div>
          </div>
        </div>
      )}

      {active === "cli" && (
        <div role="tabpanel" className="flex flex-col gap-gutter-lg p-gutter-lg md:p-gutter-xl rounded-md bg-surface-container border border-outline">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-gutter-md">
            <div className="flex flex-col justify-between gap-gutter-sm p-gutter-md rounded bg-surface border border-outline">
              <div className="flex flex-col gap-gutter-sm">
                <span className="font-mono text-mono-sm text-accent">STEP 01</span>
                <h3 className="font-title text-title-lg text-on-surface">Install via CLI</h3>
                <p className="font-body text-body-sm text-on-surface-variant">Antigravity CLI one-liner:</p>
              </div>
              <div className="flex items-center justify-between gap-gutter-sm p-2 rounded-sm bg-surface-container border border-outline min-w-0">
                <code className="font-mono text-mono-sm text-on-surface truncate min-w-0">
                  agy plugin install https://github.com/cubicreates/HoloCube
                </code>
                <CopyButton text="agy plugin install https://github.com/cubicreates/HoloCube" compact />
              </div>
            </div>
            <div className="flex flex-col justify-between gap-gutter-sm p-gutter-md rounded bg-surface border border-outline">
              <div className="flex flex-col gap-gutter-sm">
                <span className="font-mono text-mono-sm text-accent">STEP 02</span>
                <h3 className="font-title text-title-lg text-on-surface">Prime Your Session</h3>
                <p className="font-body text-body-sm text-on-surface-variant">Python 3.11+ stdlib only:</p>
              </div>
              <div className="flex items-center justify-between gap-gutter-sm p-2 rounded-sm bg-surface-container border border-outline min-w-0">
                <code className="font-mono text-mono-sm text-on-surface truncate min-w-0">
                  py -3 -m core.tools.holocube_cli prime --project-dir .
                </code>
                <CopyButton text="py -3 -m core.tools.holocube_cli prime --project-dir ." compact />
              </div>
            </div>
            <div className="flex flex-col justify-between gap-gutter-sm p-gutter-md rounded bg-surface border border-outline">
              <div className="flex flex-col gap-gutter-sm">
                <span className="font-mono text-mono-sm text-accent">STEP 03</span>
                <h3 className="font-title text-title-lg text-on-surface">Verify All 12 Capabilities</h3>
                <p className="font-body text-body-sm text-on-surface-variant">Unified Capability Broker check:</p>
              </div>
              <div className="flex items-center justify-between gap-gutter-sm p-2 rounded-sm bg-surface-container border border-outline min-w-0">
                <code className="font-mono text-mono-sm text-on-surface truncate min-w-0">
                  py -3 -m core.tools.holocube_cli doctor --project-dir .
                </code>
                <CopyButton text="py -3 -m core.tools.holocube_cli doctor --project-dir ." compact />
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
