#!/usr/bin/env node
// Holocube Node.js Tier-0 Fallback CLI — implements only verified Tier-0 safety subset.

import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import crypto from "node:crypto";
import { fileURLToPath } from "node:url";

import { NodeM1Error, runM1Tier0 } from "./m1_tier0.mjs";
import { runM2SirrpTier0 } from "./m2_tier0.mjs";
import { runM3Tier0 } from "./m3_tier0.mjs";
import { buildError, buildSuccess, emit } from "./output.mjs";
import { loadFileStrict, parseStrictJson, StrictJsonError } from "./strict_json.mjs";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const REPO_ROOT = path.resolve(__dirname, "..", "..", "..");
const SCHEMAS_DIR = path.join(REPO_ROOT, "core", "schemas");

function parseArgs(argv) {
  let asJson = false;
  const positional = [];
  const flags = {
    probeDir: null,
    holocubeHome: null,
    projectDir: ".",
    name: null,
    versionLabel: "1.0",
    classification: "TBD",
    dept: "system",
    eventType: null,
    summary: null,
    payloadJson: "{}",
    eventId: null,
    trigger: "routine_pre_op",
    pin: false,
    idempotencyKey: null,
    exportPath: null,
    opClass: null,
    steps: [],
    txId: null,
    stepId: null,
    phase: null,
    idempotency: "retry_with_key",
    usedTokens: null,
    maxTokens: null,
    reason: "",
    waiveExternalBackup: false,
    waiverReason: null,
    skillFile: null,
    inputPath: null,
    permission: null,
    action: null,
    target: null,
    scope: "PROJECT",
  };
  const takeNext = (i) => {
    if (i + 1 >= argv.length) return "";
    return argv[i + 1];
  };
  for (let i = 0; i < argv.length; i += 1) {
    const a = argv[i];
    if (a === "--json") asJson = true;
    else if (a === "--probe-dir") { flags.probeDir = takeNext(i); i += 1; }
    else if (a === "--holocube-home") { flags.holocubeHome = takeNext(i); i += 1; }
    else if (a === "--project-dir") { flags.projectDir = takeNext(i); i += 1; }
    else if (a === "--name") { flags.name = takeNext(i); i += 1; }
    else if (a === "--version-label") { flags.versionLabel = takeNext(i); i += 1; }
    else if (a === "--classification") { flags.classification = takeNext(i); i += 1; }
    else if (a === "--dept") { flags.dept = takeNext(i); i += 1; }
    else if (a === "--event-type") { flags.eventType = takeNext(i); i += 1; }
    else if (a === "--summary") { flags.summary = takeNext(i); i += 1; }
    else if (a === "--payload-json") { flags.payloadJson = takeNext(i); i += 1; }
    else if (a === "--event-id") { flags.eventId = takeNext(i); i += 1; }
    else if (a === "--trigger") { flags.trigger = takeNext(i); i += 1; }
    else if (a === "--pin") { flags.pin = true; }
    else if (a === "--idempotency-key") { flags.idempotencyKey = takeNext(i); i += 1; }
    else if (a === "--export") { flags.exportPath = takeNext(i); i += 1; }
    else if (a === "--op-class") { flags.opClass = takeNext(i); i += 1; }
    else if (a === "--step") { flags.steps.push(takeNext(i)); i += 1; }
    else if (a === "--tx-id") { flags.txId = takeNext(i); i += 1; }
    else if (a === "--step-id") { flags.stepId = takeNext(i); i += 1; }
    else if (a === "--phase") { flags.phase = takeNext(i); i += 1; }
    else if (a === "--idempotency") { flags.idempotency = takeNext(i); i += 1; }
    else if (a === "--used-tokens") { flags.usedTokens = Number(takeNext(i)); i += 1; }
    else if (a === "--max-tokens") { flags.maxTokens = Number(takeNext(i)); i += 1; }
    else if (a === "--reason") { flags.reason = takeNext(i); i += 1; }
    else if (a === "--waive-external-backup") { flags.waiveExternalBackup = true; }
    else if (a === "--waiver-reason") { flags.waiverReason = takeNext(i); i += 1; }
    else if (a === "--skill-file") { flags.skillFile = takeNext(i); i += 1; }
    else if (a === "--input") { flags.inputPath = takeNext(i); i += 1; }
    else if (a === "--permission") { flags.permission = takeNext(i); i += 1; }
    else if (a === "--action") { flags.action = takeNext(i); i += 1; }
    else if (a === "--target") { flags.target = takeNext(i); i += 1; }
    else if (a === "--scope") { flags.scope = takeNext(i); i += 1; }
    else if (a === "--keep-routine" || a === "--snapshot-id" || a === "--verify-cmd" || a === "--anchor-file" || a === "--db-sqlite" || a === "--deployment-state" || a === "--irreversible-effect" || a === "--elapsed-sec" || a === "--max-sec" || a === "--handover-id" || a === "--skill-id" || a === "--mode" || a === "--note" || a === "--target-project-id" || a === "--handover-type") { i += 1; }
    else if (a === "--confirm" || a === "--quarantine-diverged" || a === "--reconcile-accept" || a === "--no-git-bundle" || a === "--confirm-uncertain" || a === "--clear-quarantine" || a === "--simulate-fail" || a === "--ceo-authorized") { /* boolean */ }
    else positional.push(a);
  }
  return { asJson, command: positional[0] || "", rest: positional.slice(1), flags };
}

function main() {
  const { asJson, command, rest, flags } = parseArgs(process.argv.slice(2));
  const cliContract = loadFileStrict(path.join(SCHEMAS_DIR, "cli-contract.json"));
  const runtimeManifest = loadFileStrict(path.join(SCHEMAS_DIR, "runtime-compatibility.json"));
  const versionObj = loadFileStrict(path.join(REPO_ROOT, "core", "version.json"));

  const subcommand = rest[0] || "";
  const fullCmd = subcommand && cliContract.commands[command]?.subcommands ? `${command} ${subcommand}` : command;

  if (!command || !(command in cliContract.commands)) {
    const p = buildError({
      command: command || "<none>",
      exitCode: 10,
      errorCode: "UNKNOWN_COMMAND",
      message: `Unknown or missing command '${command}'.`,
      ceoBrief: {
        what_happened: "An unrecognized Holocube command was invoked.",
        why_holocube_stopped: "Only commands defined in cli-contract.json are supported.",
        risk_if_ignored: "None.",
        action_required: "Invoke a valid command from cli-contract.json.",
      },
    });
    emit(p, asJson);
    process.exit(10);
  }

  const spec = cliContract.commands[command];
  if (!spec.currently_implemented) {
    const p = buildError({
      command: fullCmd,
      exitCode: 30,
      errorCode: "MILESTONE_NOT_YET_IMPLEMENTED",
      message: `Command '${command}' is scheduled for Milestone ${spec.implemented_in_milestone} and is not implemented in ${versionObj.current_milestone}.`,
      executionOutcome: "NOT_STARTED",
      verificationLevel: "NOT_TESTED",
      ceoBrief: {
        what_happened: `The '${command}' command was invoked during Milestone ${versionObj.current_milestone}.`,
        why_holocube_stopped: `'${command}' belongs to Milestone ${spec.implemented_in_milestone} and has not been built yet.`,
        risk_if_ignored: "Pretending an unbuilt command succeeded would violate Holocube truthfulness.",
        action_required: `Wait until Milestone ${spec.implemented_in_milestone} is authorized and implemented.`,
      },
    });
    emit(p, asJson);
    process.exit(30);
  }

  const subSpec = spec.subcommands && subcommand ? spec.subcommands[subcommand] : null;
  const nodeSupported = subSpec ? subSpec.tier0_node_supported : spec.tier0_node_supported;
  if (!nodeSupported) {
    const minPy = runtimeManifest.runtimes.python.minimum_supported_version;
    const p = buildError({
      command: fullCmd,
      exitCode: 78,
      errorCode: "CAPABILITY_UNAVAILABLE_IN_FALLBACK",
      message: `Command '${fullCmd}' requires Python >= ${minPy} and is not implemented in the Node.js Tier-0 fallback.`,
      executionOutcome: "BLOCKED",
      verificationLevel: "NOT_TESTED",
      ceoBrief: {
        what_happened: `Holocube ran '${fullCmd}' under the limited Node.js fallback runtime.`,
        why_holocube_stopped: `'${fullCmd}' requires the primary Python 3.11+ engine and Node does not fake parity.`,
        risk_if_ignored: "Running an incomplete approximation could miss schema, SIRRP, or safety checks.",
        action_required: `Run this command with Python >= ${minPy} (e.g., 'py -3' on Windows or 'python3' on Unix).`,
      },
    });
    emit(p, asJson);
    process.exit(78);
  }

  try {
    if (command === "version") {
      const p = buildSuccess({
        command: "version",
        executionOutcome: "COMPLETED",
        verificationLevel: "STRUCTURALLY_VERIFIED",
        certificationStatus: "NOT_APPLICABLE",
        data: versionObj,
      });
      emit(p, asJson);
      process.exit(0);
    }

    if (command === "env") {
      const nodeVer = process.versions.node;
      const minNode = runtimeManifest.runtimes.node.minimum_supported_version;
      const data = {
        os: { system: os.platform(), release: os.release(), machine: os.arch() },
        compatibility_manifest_version: runtimeManifest.schema_version,
        fallback_mode: "node_tier0",
        node: {
          installed: true,
          version: nodeVer,
          executable: process.execPath,
          minimum_supported_version: minNode,
        },
      };
      if (flags.probeDir) {
        const token = crypto.randomBytes(5).toString("hex");
        const probeFile = path.join(flags.probeDir, `.holocube-probe-${token}.tmp`);
        fs.writeFileSync(probeFile, "holocube_probe", { flag: "wx" });
        const content = fs.readFileSync(probeFile, "utf8");
        fs.unlinkSync(probeFile);
        data.write_probe = { probe_dir: flags.probeDir, writable: content === "holocube_probe", cleaned_up: true };
      }
      const p = buildSuccess({
        command: "env",
        executionOutcome: "COMPLETED",
        verificationLevel: "INTEGRITY_VERIFIED",
        certificationStatus: "NOT_APPLICABLE",
        data,
      });
      emit(p, asJson);
      process.exit(0);
    }

    if (command === "parse-strict-json") {
      const target = rest[0];
      if (!target) {
        throw new StrictJsonError("INVALID_JSON_SYNTAX", "Missing input path argument.", {
          what_happened: "No JSON input path was supplied to parse-strict-json.",
          why_holocube_stopped: "An input file path or '-' for stdin is required.",
          risk_if_ignored: "None.",
          action_required: "Provide a JSON file path or '-' for stdin.",
        });
      }
      const raw = target === "-" ? fs.readFileSync(0, "utf8") : fs.readFileSync(target, "utf8");
      const parsed = parseStrictJson(raw);
      const p = buildSuccess({
        command: "parse-strict-json",
        executionOutcome: "COMPLETED",
        verificationLevel: "STRUCTURALLY_VERIFIED",
        certificationStatus: "NOT_APPLICABLE",
        data: { source: target === "-" ? "<stdin>" : target, parsed_type: Array.isArray(parsed) ? "list" : typeof parsed, value: parsed },
      });
      emit(p, asJson);
      process.exit(0);
    }

    if (command === "project" || command === "ledger" || command === "backup") {
      const res = runM1Tier0({ command, subcommand, flags, repoRoot: REPO_ROOT });
      const p = buildSuccess({
        command: fullCmd,
        executionOutcome: "COMPLETED",
        verificationLevel: "INTEGRITY_VERIFIED",
        certificationStatus: "NOT_APPLICABLE",
        data: res,
      });
      emit(p, asJson);
      process.exit(0);
    }

    if (command === "sirrp") {
      const { data, certificationStatus } = runM2SirrpTier0({ subcommand, flags });
      const p = buildSuccess({
        command: fullCmd,
        executionOutcome: "COMPLETED",
        verificationLevel: "INTEGRITY_VERIFIED",
        certificationStatus,
        data,
      });
      emit(p, asJson);
      process.exit(0);
    }

    if (command === "handover" || command === "guard" || command === "skill") {
      const data = runM3Tier0({ command, subcommand, flags, repoRoot: REPO_ROOT });
      const p = buildSuccess({
        command: fullCmd,
        executionOutcome: "COMPLETED",
        verificationLevel: "INTEGRITY_VERIFIED",
        certificationStatus: "NOT_APPLICABLE",
        data,
      });
      emit(p, asJson);
      process.exit(0);
    }
  } catch (err) {
    if (err instanceof StrictJsonError || err instanceof NodeM1Error) {
      const p = buildError({
        command: fullCmd,
        exitCode: err.exitCode,
        errorCode: err.errorCode,
        message: err.message,
        ceoBrief: err.ceoBrief,
        executionOutcome: err.executionOutcome || "FAILED",
      });
      emit(p, asJson);
      process.exit(err.exitCode);
    }
    const p = buildError({
      command: fullCmd,
      exitCode: 90,
      errorCode: "INTERNAL_IO_ERROR",
      message: err instanceof Error ? err.message : String(err),
      ceoBrief: {
        what_happened: "An unexpected I/O error occurred in the Node.js Tier-0 fallback.",
        why_holocube_stopped: "Failing closed prevents silent corruption.",
        risk_if_ignored: "Partial execution could leave unclear state.",
        action_required: "Inspect the error message and report it as a defect.",
      },
    });
    emit(p, asJson);
    process.exit(90);
  }
}

main();
