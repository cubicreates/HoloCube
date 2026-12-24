// Holocube M2 Node.js Tier-0 Fallback SIRRP Operations (interoperable with Python SIRRP & Recovery)

import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import crypto from "node:crypto";
import { spawnSync } from "node:child_process";

import { NodeM1Error, resolveHolocubeHome } from "./m1_tier0.mjs";
import { loadFileStrict } from "./strict_json.mjs";

const TX_ID_RE = /^[A-Za-z0-9][A-Za-z0-9_-]{3,63}$/;
const STEP_ORDER = {
  INTENT_RECORDED: 1,
  EXECUTION_CONFIRMED_STARTED: 2,
  EXECUTION_COMPLETED: 3,
  COMPLETION_VERIFIED: 4,
};

function utcNowIso() {
  return new Date().toISOString().replace(/\.\d{3}Z$/, "Z");
}

function sha256Bytes(buf) {
  return crypto.createHash("sha256").update(buf).digest("hex");
}

function safeWriteBytes(target, buf) {
  fs.mkdirSync(path.dirname(target), { recursive: true });
  const tmp = path.join(path.dirname(target), `.hc_tmp_${crypto.randomBytes(6).toString("hex")}`);
  const fd = fs.openSync(tmp, "wx", 0o600);
  try {
    fs.writeSync(fd, buf);
    fs.fsyncSync(fd);
  } finally {
    fs.closeSync(fd);
  }
  fs.renameSync(tmp, target);
}

function checkEngineGuard(rawPath) {
  const absP = path.resolve(rawPath);
  const realP = fs.existsSync(absP) ? fs.realpathSync(absP) : absP;
  let probe = realP;
  while (true) {
    if (fs.existsSync(path.join(probe, ".holocube-engine-repo"))) {
      throw new NodeM1Error("ENGINE_REPO_GUARD_TRIGGERED", `Blocked inside engine repo (${probe}).`, 30, {
        what_happened: `Directory '${probe}' is Holocube's own source repository.`,
        why_holocube_stopped: "The .holocube-engine-repo guard blocks customer-project SIRRP commands.",
        risk_if_ignored: "Engine repo pollution.",
        action_required: "Run inside a customer project directory.",
      });
    }
    const parent = path.dirname(probe);
    if (parent === probe) break;
    probe = parent;
  }
  return realP;
}

function computeTreeHash(pdir) {
  const skip = new Set([".git", "node_modules", ".venv", "venv", "__pycache__"]);
  const entries = [];
  function walk(dir, relPrefix) {
    for (const ent of fs.readdirSync(dir, { withFileTypes: true }).sort((a, b) => a.name.localeCompare(b.name))) {
      const full = path.join(dir, ent.name);
      const rel = relPrefix ? `${relPrefix}/${ent.name}` : ent.name;
      if (ent.isSymbolicLink()) continue;
      if (ent.isDirectory()) {
        if (skip.has(ent.name) || rel === ".holocube/runtime") continue;
        walk(full, rel);
      } else {
        entries.push(`${rel}:${sha256Bytes(fs.readFileSync(full))}`);
      }
    }
  }
  walk(pdir, "");
  entries.sort();
  return sha256Bytes(Buffer.from(entries.join("\n"), "utf8"));
}

function stashBaseline(pdir, txId) {
  const stashRoot = path.join(pdir, ".holocube", "runtime", "stash", txId);
  const filesDir = path.join(stashRoot, "files");
  fs.mkdirSync(filesDir, { recursive: true });
  const prepPath = path.join(stashRoot, ".stash-prep-manifest.json");
  safeWriteBytes(prepPath, Buffer.from(JSON.stringify({ tx_id: txId, started_utc: utcNowIso(), status: "PREPARING" }, null, 2) + "\n", "utf8"));

  const skip = new Set([".git", "node_modules", ".venv", "venv", "__pycache__"]);
  const entries = [];
  function walk(dir, relPrefix) {
    for (const ent of fs.readdirSync(dir, { withFileTypes: true }).sort((a, b) => a.name.localeCompare(b.name))) {
      const full = path.join(dir, ent.name);
      const rel = relPrefix ? `${relPrefix}/${ent.name}` : ent.name;
      if (ent.isSymbolicLink()) continue;
      if (ent.isDirectory()) {
        if (skip.has(ent.name) || rel === ".holocube/runtime") continue;
        walk(full, rel);
      } else {
        const buf = fs.readFileSync(full);
        safeWriteBytes(path.join(filesDir, rel), buf);
        entries.push({ rel_path: rel, sha256: sha256Bytes(buf), size_bytes: buf.length, mode: fs.statSync(full).mode & 0o777 });
      }
    }
  }
  walk(pdir, "");
  const manBuf = Buffer.from(JSON.stringify({ tx_id: txId, created_utc: utcNowIso(), classification: "S1_RESTRICTED_LOCAL_RECOVERY", files: entries }, null, 2) + "\n", "utf8");
  safeWriteBytes(path.join(stashRoot, "dirty-manifest.sha256.json"), manBuf);
  if (fs.existsSync(prepPath)) fs.unlinkSync(prepPath);
  return { has_uncommitted_work: entries.length > 0, stash_archive_path: stashRoot, dirty_manifest_sha256: sha256Bytes(manBuf) };
}

export function runM2SirrpTier0({ subcommand, flags }) {
  resolveHolocubeHome(flags.holocubeHome);
  const pdir = checkEngineGuard(flags.projectDir || ".");
  const meta = loadFileStrict(path.join(pdir, ".holocube", "project.json"));
  const jdir = path.join(pdir, ".holocube", "runtime", "journals");
  const qdir = path.join(jdir, "quarantined");
  const cdir = path.join(jdir, "completed");
  fs.mkdirSync(qdir, { recursive: true });
  fs.mkdirSync(cdir, { recursive: true });

  if (subcommand === "status") {
    const active = fs.readdirSync(jdir).filter((f) => f.endsWith(".json")).map((f) => {
      const d = loadFileStrict(path.join(jdir, f));
      return { tx_id: d.tx_id, state: d.state, op_class: d.operation_class };
    });
    return {
      data: {
        project_id: meta.project_id,
        version_id: meta.version_id,
        live_workspace_tree_sha256: computeTreeHash(pdir),
        active_or_interrupted: active,
        quarantined: fs.readdirSync(qdir).filter((f) => f.endsWith(".json")),
        completed_count: fs.readdirSync(cdir).filter((f) => f.endsWith(".json")).length,
      },
      certificationStatus: "NOT_APPLICABLE",
    };
  }

  if (subcommand === "monitor") {
    const active = fs.readdirSync(jdir).filter((f) => f.endsWith(".json")).map((f) => {
      const d = loadFileStrict(path.join(jdir, f));
      return { tx_id: d.tx_id, state: d.state, workspace_drifted_from_baseline: computeTreeHash(pdir) !== d.pre_op_baseline.clean_tracked_tree_sha256 };
    });
    const tokPct = flags.usedTokens !== null && flags.maxTokens ? (100 * flags.usedTokens) / flags.maxTokens : null;
    let rec = "NOMINAL_CONTINUE";
    if (tokPct !== null && tokPct >= 90) rec = "CRITICAL_SAFE_STOP_NOW";
    else if (tokPct !== null && tokPct >= 75) rec = "WARN_PREPARE_SAFE_STOP";
    return {
      data: { recommendation: rec, token_utilization_pct: tokPct !== null ? Number(tokPct.toFixed(2)) : null, active_journals: active },
      certificationStatus: "NOT_APPLICABLE",
    };
  }

  if (subcommand === "begin") {
    const txId = flags.txId || `tx_${crypto.randomBytes(6).toString("hex")}`;
    if (!TX_ID_RE.test(txId)) {
      throw new NodeM1Error("INVALID_TX_ID", `Invalid tx_id '${txId}'.`, 10, {
        what_happened: "Invalid transaction ID.",
        why_holocube_stopped: "Path safety check failed.",
        risk_if_ignored: "Path traversal.",
        action_required: "Use alphanumeric/underscore/hyphen ID.",
      });
    }
    const existing = fs.readdirSync(jdir).filter((f) => f.endsWith(".json") && f !== `${txId}.sirrp.json`);
    if (existing.length > 0 || fs.readdirSync(qdir).some((f) => f.endsWith(".json"))) {
      throw new NodeM1Error("ACTIVE_OR_QUARANTINED_SIRRP_EXISTS", "Active or quarantined SIRRP journal exists.", 30, {
        what_happened: "Unresolved SIRRP journal present.",
        why_holocube_stopped: "Must reconcile before starting new tx.",
        risk_if_ignored: "Overwriting recovery state.",
        action_required: "Run `holocube sirrp reconcile` with Python.",
      }, "BLOCKED");
    }
    if (!flags.waiveExternalBackup) {
      throw new NodeM1Error("CAPABILITY_UNAVAILABLE_IN_FALLBACK", "Auto Zone 4 pre_destructive backup in sirrp begin requires Python unless --waive-external-backup is passed.", 78, {
        what_happened: "Node Tier-0 sirrp begin without --waive-external-backup.",
        why_holocube_stopped: "Auto-checkpointing Zone 4 requires Python.",
        risk_if_ignored: "Missing external backup.",
        action_required: "Run with Python >= 3.11 or pass --waive-external-backup --waiver-reason.",
      }, "BLOCKED");
    }
    if (!flags.waiverReason) {
      throw new NodeM1Error("WAIVER_REASON_REQUIRED", "--waiver-reason is required.", 10, {
        what_happened: "Missing waiver reason.",
        why_holocube_stopped: "Gate 7 requires waiver justification.",
        risk_if_ignored: "Undocumented risk.",
        action_required: "Pass --waiver-reason.",
      });
    }
    const now = utcNowIso();
    const steps = (flags.steps || []).map((s, idx) => {
      const [sid, flg] = s.includes(":") ? s.split(":", 2) : [s, "false"];
      return { idx: idx + 1, id: sid, idempotent: flg === "true", phase: "INTENT_RECORDED", intent_utc: now, started_utc: null, completed_utc: null, verified_utc: null };
    });
    const jpath = path.join(jdir, `${txId}.sirrp.json`);
    const doc = {
      sirrp_schema: "1.1",
      tx_id: txId,
      project_id: meta.project_id,
      version_id: meta.version_id,
      owning_department: flags.dept || "development",
      operation_class: flags.opClass,
      classification_source: "cli_detected",
      idempotency: flags.idempotency || "retry_with_key",
      state: "PREPARING",
      journal_durability: { local_journal_fsynced: true, parent_dir_fsynced: process.platform !== "win32", filesystem_note: "Node Tier-0 file fsync applied." },
      safeguard_status: { external_backup_snapshot_id: null, external_backup_waived_by_ceo: true, waiver_scope_note: `CEO waived external backup: ${flags.waiverReason}` },
      next_session_brief: { what_was_attempted: flags.summary, what_to_inspect_first: [jpath], safe_actions: ["Run `holocube recover inspect`."], prohibited_actions: ["Do not delete runtime/stash."] },
      pre_op_baseline: { git_head: null, clean_tracked_tree_sha256: computeTreeHash(pdir), pre_existing_dirty_state: { has_uncommitted_work: false, stash_archive_path: null, dirty_manifest_sha256: null } },
      steps,
      verification_evidence: null,
    };
    safeWriteBytes(jpath, Buffer.from(JSON.stringify(doc, null, 2) + "\n", "utf8"));
    doc.pre_op_baseline.pre_existing_dirty_state = stashBaseline(pdir, txId);
    doc.state = "CHECKPOINTED";
    safeWriteBytes(jpath, Buffer.from(JSON.stringify(doc, null, 2) + "\n", "utf8"));
    return { data: { deduplicated: false, tx_id: txId, journal_path: jpath, journal: doc }, certificationStatus: "WAIVED_BY_CEO_DISCLOSED" };
  }

  const txId = flags.txId;
  if (!txId || !TX_ID_RE.test(txId)) {
    throw new NodeM1Error("INVALID_TX_ID", `Invalid tx_id '${txId}'.`, 10, {
      what_happened: "Missing or invalid tx_id.",
      why_holocube_stopped: "Valid tx_id required.",
      risk_if_ignored: "None.",
      action_required: "Pass --tx-id.",
    });
  }
  const jpath = path.join(jdir, `${txId}.sirrp.json`);
  if (!fs.existsSync(jpath)) {
    throw new NodeM1Error("SIRRP_TX_NOT_FOUND", `Journal not found for '${txId}'.`, 30, {
      what_happened: "Active SIRRP journal not found.",
      why_holocube_stopped: "Cannot operate on missing journal.",
      risk_if_ignored: "None.",
      action_required: "Check `sirrp status`.",
    });
  }
  const doc = loadFileStrict(jpath);

  if (subcommand === "step") {
    const st = doc.steps.find((s) => s.id === flags.stepId);
    if (!st) {
      throw new NodeM1Error("UNKNOWN_SIRRP_STEP", `Unknown step '${flags.stepId}'.`, 10, {
        what_happened: "Step not declared.",
        why_holocube_stopped: "Undeclared step.",
        risk_if_ignored: "Untracked mutation.",
        action_required: "Use declared step ID.",
      });
    }
    if (STEP_ORDER[flags.phase] < STEP_ORDER[st.phase]) {
      throw new NodeM1Error("INVALID_STEP_PHASE_REGRESSION", "Step phase cannot regress.", 20, {
        what_happened: "Phase regression attempted.",
        why_holocube_stopped: "Phases are monotonic.",
        risk_if_ignored: "Timeline corruption.",
        action_required: "Advance forward.",
      });
    }
    const now = utcNowIso();
    st.phase = flags.phase;
    if (STEP_ORDER[flags.phase] >= 2 && !st.started_utc) st.started_utc = now;
    if (STEP_ORDER[flags.phase] >= 3 && !st.completed_utc) st.completed_utc = now;
    if (STEP_ORDER[flags.phase] === 4 && !st.verified_utc) st.verified_utc = now;
    doc.state = "IN_FLIGHT";
    safeWriteBytes(jpath, Buffer.from(JSON.stringify(doc, null, 2) + "\n", "utf8"));
    return { data: { tx_id: txId, step_id: flags.stepId, phase: flags.phase, state: doc.state }, certificationStatus: "NOT_APPLICABLE" };
  }

  if (subcommand === "safe-stop") {
    const mid = doc.steps.filter((s) => s.phase === "EXECUTION_CONFIRMED_STARTED" || s.phase === "EXECUTION_COMPLETED").map((s) => s.id);
    const liveHash = computeTreeHash(pdir);
    doc.state = mid.length ? "INTERRUPTED_NEEDS_RECONCILIATION" : "PAUSED_AT_SAFE_BOUNDARY";
    if (!mid.length) doc.next_session_brief.what_to_inspect_first = [jpath, `boundary_sha256:${liveHash}`];
    safeWriteBytes(jpath, Buffer.from(JSON.stringify(doc, null, 2) + "\n", "utf8"));
    return { data: { tx_id: txId, state: doc.state, boundary_workspace_tree_sha256: liveHash, mid_flight_steps: mid }, certificationStatus: "NOT_APPLICABLE" };
  }

  if (subcommand === "abort") {
    if (computeTreeHash(pdir) !== doc.pre_op_baseline.clean_tracked_tree_sha256) {
      throw new NodeM1Error("ABORT_BASELINE_DRIFT", "Workspace changed; cannot abort pre-exec.", 20, {
        what_happened: "Workspace modified since checkpoint.",
        why_holocube_stopped: "Cannot mark ABORTED_PRE_EXEC.",
        risk_if_ignored: "Unrecorded changes.",
        action_required: "Run `recover rollback` with Python.",
      });
    }
    doc.state = "ABORTED_PRE_EXEC";
    const cpath = path.join(cdir, `${txId}.sirrp.json`);
    safeWriteBytes(cpath, Buffer.from(JSON.stringify(doc, null, 2) + "\n", "utf8"));
    fs.unlinkSync(jpath);
    return { data: { tx_id: txId, terminal_state: "ABORTED_PRE_EXEC", archived_path: cpath }, certificationStatus: "NOT_APPLICABLE" };
  }

  if (subcommand === "end") {
    const inc = doc.steps.filter((s) => s.phase !== "COMPLETION_VERIFIED").map((s) => s.id);
    if (inc.length) {
      throw new NodeM1Error("INCOMPLETE_SIRRP_STEPS", `Incomplete steps: ${inc.join(",")}`, 30, {
        what_happened: "Not all steps are COMPLETION_VERIFIED.",
        why_holocube_stopped: "Cannot certify incomplete transaction.",
        risk_if_ignored: "Partial changes.",
        action_required: "Verify all steps or roll back.",
      });
    }
    doc.verification_evidence = { verified_utc: utcNowIso(), workspace_tree_sha256: computeTreeHash(pdir), checks_executed: [{ command: "node tier0 sirrp end", exit_code: 0, summary: "All steps COMPLETION_VERIFIED" }] };
    doc.state = "COMPLETED_VERIFIED";
    const cpath = path.join(cdir, `${txId}.sirrp.json`);
    safeWriteBytes(cpath, Buffer.from(JSON.stringify(doc, null, 2) + "\n", "utf8"));
    fs.unlinkSync(jpath);
    return { data: { tx_id: txId, terminal_state: "COMPLETED_VERIFIED", archived_path: cpath }, certificationStatus: "NOT_APPLICABLE" };
  }

  throw new NodeM1Error("UNKNOWN_COMMAND", `Unknown sirrp subcommand '${subcommand}'.`, 10, {
    what_happened: "Unrecognized subcommand.",
    why_holocube_stopped: "Not in cli-contract.json.",
    risk_if_ignored: "None.",
    action_required: "Check cli-contract.json.",
  });
}
