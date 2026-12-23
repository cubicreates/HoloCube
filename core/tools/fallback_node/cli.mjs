#!/usr/bin/env node
// Holocube Node.js Tier-0 Fallback CLI — implements only verified Tier-0 safety subset.

import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import crypto from "node:crypto";
import { fileURLToPath } from "node:url";

import { buildError, buildSuccess, emit } from "./output.mjs";
import { loadFileStrict, parseStrictJson, StrictJsonError } from "./strict_json.mjs";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const REPO_ROOT = path.resolve(__dirname, "..", "..", "..");
const SCHEMAS_DIR = path.join(REPO_ROOT, "core", "schemas");

function parseArgs(argv) {
  let asJson = false;
  const positional = [];
  let probeDir = null;
  for (let i = 0; i < argv.length; i += 1) {
    const a = argv[i];
    if (a === "--json") {
      asJson = true;
    } else if (a === "--probe-dir" && i + 1 < argv.length) {
      probeDir = argv[i + 1];
      i += 1;
    } else {
      positional.push(a);
    }
  }
  return { asJson, command: positional[0] || "", rest: positional.slice(1), probeDir };
}

function main() {
  const { asJson, command, rest, probeDir } = parseArgs(process.argv.slice(2));
  const cliContract = loadFileStrict(path.join(SCHEMAS_DIR, "cli-contract.json"));
  const runtimeManifest = loadFileStrict(path.join(SCHEMAS_DIR, "runtime-compatibility.json"));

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
      command,
      exitCode: 30,
      errorCode: "MILESTONE_NOT_YET_IMPLEMENTED",
      message: `Command '${command}' is scheduled for Milestone ${spec.implemented_in_milestone} and is not implemented in M0.`,
      executionOutcome: "NOT_STARTED",
      verificationLevel: "NOT_TESTED",
      ceoBrief: {
        what_happened: `The '${command}' command was invoked during Milestone M0.`,
        why_holocube_stopped: `'${command}' belongs to Milestone ${spec.implemented_in_milestone} and has not been built yet.`,
        risk_if_ignored: "Pretending an unbuilt command succeeded would violate Holocube truthfulness.",
        action_required: `Wait until Milestone ${spec.implemented_in_milestone} is authorized and implemented.`,
      },
    });
    emit(p, asJson);
    process.exit(30);
  }

  if (!spec.tier0_node_supported) {
    const minPy = runtimeManifest.runtimes.python.minimum_supported_version;
    const p = buildError({
      command,
      exitCode: 78,
      errorCode: "CAPABILITY_UNAVAILABLE_IN_FALLBACK",
      message: `Command '${command}' requires Python >= ${minPy} and is not implemented in the Node.js Tier-0 fallback.`,
      executionOutcome: "BLOCKED",
      verificationLevel: "NOT_TESTED",
      ceoBrief: {
        what_happened: `Holocube ran '${command}' under the limited Node.js fallback runtime.`,
        why_holocube_stopped: `'${command}' requires the primary Python 3.11+ engine and Node does not fake parity.`,
        risk_if_ignored: "Running an incomplete approximation could miss schema or path safety checks.",
        action_required: `Run this command with Python >= ${minPy} (e.g., 'py -3' on Windows or 'python3' on Unix).`,
      },
    });
    emit(p, asJson);
    process.exit(78);
  }

  try {
    if (command === "version") {
      const data = loadFileStrict(path.join(REPO_ROOT, "core", "version.json"));
      const p = buildSuccess({
        command: "version",
        executionOutcome: "COMPLETED",
        verificationLevel: "STRUCTURALLY_VERIFIED",
        certificationStatus: "NOT_APPLICABLE",
        data,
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
      if (probeDir) {
        const token = crypto.randomBytes(5).toString("hex");
        const probeFile = path.join(probeDir, `.holocube-probe-${token}.tmp`);
        fs.writeFileSync(probeFile, "holocube_probe", { flag: "wx" });
        const content = fs.readFileSync(probeFile, "utf8");
        fs.unlinkSync(probeFile);
        data.write_probe = { probe_dir: probeDir, writable: content === "holocube_probe", cleaned_up: true };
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
  } catch (err) {
    if (err instanceof StrictJsonError) {
      const p = buildError({
        command,
        exitCode: err.exitCode,
        errorCode: err.errorCode,
        message: err.message,
        ceoBrief: err.ceoBrief,
      });
      emit(p, asJson);
      process.exit(err.exitCode);
    }
    const p = buildError({
      command,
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
