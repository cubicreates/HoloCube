// Holocube M1 Node.js Tier-0 Fallback Operations (interoperable with Python primary engine)

import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import crypto from "node:crypto";
import { spawnSync } from "node:child_process";

import { loadFileStrict, parseStrictJson } from "./strict_json.mjs";

export class NodeM1Error extends Error {
  constructor(errorCode, message, exitCode, ceoBrief, executionOutcome = "FAILED") {
    super(message);
    this.errorCode = errorCode;
    this.exitCode = exitCode;
    this.ceoBrief = ceoBrief;
    this.executionOutcome = executionOutcome;
  }
}

function utcNowIso() {
  return new Date().toISOString().replace(/\.\d{3}Z$/, "Z");
}

function sha256Bytes(buf) {
  return crypto.createHash("sha256").update(buf).digest("hex");
}

function sha256File(fp) {
  return sha256Bytes(fs.readFileSync(fp));
}

function sortKeysDeep(val) {
  if (Array.isArray(val)) return val.map(sortKeysDeep);
  if (val && typeof val === "object") {
    const out = {};
    for (const k of Object.keys(val).sort()) {
      out[k] = sortKeysDeep(val[k]);
    }
    return out;
  }
  return val;
}

export function canonicalJsonBytes(obj) {
  return Buffer.from(JSON.stringify(sortKeysDeep(obj)), "utf8");
}

export function computeEventSha256(ev) {
  const body = {};
  for (const [k, v] of Object.entries(ev)) {
    if (k !== "entry_sha256") body[k] = v;
  }
  return sha256Bytes(canonicalJsonBytes(body));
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

function checkReparseAndEngineGuard(rawPath, forbidEngineRepo = true) {
  if (!rawPath || /[\x00-\x1f\x7f]/.test(rawPath)) {
    throw new NodeM1Error("INVALID_PATH", "Invalid or empty path.", 10, {
      what_happened: "An invalid path was supplied.",
      why_holocube_stopped: "Path safety validation failed.",
      risk_if_ignored: "Unintended filesystem access.",
      action_required: "Provide a valid directory path.",
    });
  }
  if (rawPath.startsWith("\\\\") && !rawPath.startsWith("\\\\?\\")) {
    throw new NodeM1Error("UNC_PATH_BLOCKED", `Network UNC path '${rawPath}' is blocked.`, 40, {
      what_happened: "A network UNC path was supplied.",
      why_holocube_stopped: "Network shares lack safe lock and durability guarantees.",
      risk_if_ignored: "Ledger or backup corruption.",
      action_required: "Use a local path.",
    });
  }
  const absP = path.resolve(rawPath);
  const parts = absP.split(path.sep);
  let cur = parts[0] + (absP.startsWith(path.sep) ? "" : path.sep);
  for (let i = 1; i < parts.length; i += 1) {
    if (!parts[i]) continue;
    cur = path.join(cur, parts[i]);
    if (!fs.existsSync(cur)) break;
    const st = fs.lstatSync(cur);
    if (st.isSymbolicLink()) {
      throw new NodeM1Error("REPARSE_POINT_DETECTED", `Blocked symbolic link at ${cur}.`, 40, {
        what_happened: `Detected a symbolic link along '${cur}'.`,
        why_holocube_stopped: "Symlinks can escape authorized boundaries.",
        risk_if_ignored: "External files could be overwritten.",
        action_required: "Use a direct non-linked path.",
      });
    }
  }
  const realP = fs.existsSync(absP) ? fs.realpathSync(absP) : absP;
  if (forbidEngineRepo) {
    let probe = realP;
    while (true) {
      if (fs.existsSync(path.join(probe, ".holocube-engine-repo"))) {
        throw new NodeM1Error(
          "ENGINE_REPO_GUARD_TRIGGERED",
          `Customer project operation blocked inside Holocube engine repository (${probe}).`,
          30,
          {
            what_happened: `Directory '${probe}' is Holocube's own source repository.`,
            why_holocube_stopped: "The .holocube-engine-repo guard prevents treating Holocube itself as a customer project.",
            risk_if_ignored: "Customer files could pollute Holocube's canonical source.",
            action_required: "Run project commands inside a separate project directory.",
          }
        );
      }
      const parent = path.dirname(probe);
      if (parent === probe) break;
      probe = parent;
    }
  }
  return realP;
}

export function resolveHolocubeHome(override) {
  let raw = override && override.trim() ? override.trim() : (process.env.HOLOCUBE_HOME || "").trim();
  if (!raw) {
    if (process.platform === "win32") {
      raw = process.env.LOCALAPPDATA
        ? path.join(process.env.LOCALAPPDATA, "holocube")
        : path.join(os.homedir(), ".holocube");
    } else {
      raw = path.join(os.homedir(), ".holocube");
    }
  }
  return checkReparseAndEngineGuard(raw, true);
}

function ensureGlobalZones(hcHome) {
  const zones = {
    home: hcHome,
    core: path.join(hcHome, "core"),
    company: path.join(hcHome, "company"),
    projects: path.join(hcHome, "projects"),
    backups: path.join(hcHome, "backups"),
  };
  for (const z of Object.values(zones)) fs.mkdirSync(z, { recursive: true });
  for (const s of ["departments", "skills", "platform-adapters", "workflows", "tools"]) {
    fs.mkdirSync(path.join(zones.core, s), { recursive: true });
  }
  for (const s of ["constitution-overrides", "global-preferences", "custom-policies", "promoted-lessons"]) {
    fs.mkdirSync(path.join(zones.company, s), { recursive: true });
  }
  const cm = path.join(zones.company, "company-manifest.json");
  if (!fs.existsSync(cm)) {
    safeWriteBytes(
      cm,
      Buffer.from(
        JSON.stringify(
          { schema_version: "1.0", owner: "CEO", note: "CEO-owned global policies and preferences; updater must never overwrite.", created_utc: utcNowIso() },
          null,
          2
        ) + "\n",
        "utf8"
      )
    );
  }
  const sl = path.join(hcHome, "storage-layout.json");
  if (!fs.existsSync(sl)) {
    safeWriteBytes(
      sl,
      Buffer.from(JSON.stringify({ schema_version: "1.0", identity: "holocube", zones: ["core", "company", "projects", "backups"], created_utc: utcNowIso() }, null, 2) + "\n", "utf8")
    );
  }
  return zones;
}

function slugify(name) {
  return (name.trim().toLowerCase().replace(/[^a-z0-9-]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 50) || "project");
}

function getLocalMachineId() {
  if (process.env.HOLOCUBE_TEST_MACHINE_ID) return process.env.HOLOCUBE_TEST_MACHINE_ID;
  return crypto.createHash("sha256").update(`${os.hostname()}:${os.userInfo().username}`).digest("hex").slice(0, 24);
}

function withLedgerLock(ledgerDir, worktree, fn) {
  fs.mkdirSync(ledgerDir, { recursive: true });
  const lockPath = path.join(ledgerDir, ".lock.json");
  const lockId = crypto.randomBytes(6).toString("hex");
  const doc = {
    lock_id: lockId,
    machine_id: getLocalMachineId(),
    hostname: os.hostname(),
    pid: process.pid,
    worktree,
    acquired_utc: utcNowIso(),
    acquired_epoch: Date.now() / 1000,
    ttl_sec: 120,
  };
  try {
    const fd = fs.openSync(lockPath, "wx", 0o600);
    try {
      fs.writeSync(fd, Buffer.from(JSON.stringify(doc, null, 2) + "\n", "utf8"));
      fs.fsyncSync(fd);
    } finally {
      fs.closeSync(fd);
    }
  } catch (err) {
    if (err && err.code === "EEXIST") {
      const existing = loadFileStrict(lockPath);
      if (existing.machine_id !== doc.machine_id) {
        throw new NodeM1Error("LOCK_UNCERTAIN_REMOTE_HOST", "Ledger lock held by another host.", 50, {
          what_happened: "Another computer holds the ledger lock.",
          why_holocube_stopped: "Remote locks are never auto-broken.",
          risk_if_ignored: "Ledger fork/corruption.",
          action_required: "Clear lock manually once remote session is idle.",
        }, "BLOCKED");
      }
      throw new NodeM1Error("LOCK_CONTENTION_ACTIVE", `Ledger lock held by PID ${existing.pid}.`, 50, {
        what_happened: "Another Holocube process holds the ledger lock.",
        why_holocube_stopped: "Ledger appends must be serialized.",
        risk_if_ignored: "Hash chain corruption.",
        action_required: "Wait for the other process or inspect the lock.",
      }, "BLOCKED");
    }
    throw err;
  }
  try {
    return fn();
  } finally {
    try {
      const cur = loadFileStrict(lockPath);
      if (cur.lock_id === lockId) fs.unlinkSync(lockPath);
    } catch {
      // ignore
    }
  }
}

function verifyLedgerDir(ledgerDir) {
  const eventsPath = path.join(ledgerDir, "events.jsonl");
  if (!fs.existsSync(eventsPath)) {
    throw new NodeM1Error("LEDGER_NOT_FOUND", `Ledger not found at ${eventsPath}.`, 30, {
      what_happened: "Canonical Umbrella Ledger does not exist.",
      why_holocube_stopped: "Cannot verify uninitialized ledger.",
      risk_if_ignored: "Missing history.",
      action_required: "Run `project init` or `project attach` first.",
    });
  }
  const raw = fs.readFileSync(eventsPath, "utf8");
  if (raw.length > 0 && !raw.endsWith("\n")) {
    throw new NodeM1Error("LEDGER_TORN_TAIL_DETECTED", "Torn trailing line in events.jsonl.", 10, {
      what_happened: "Last line of events.jsonl is incomplete.",
      why_holocube_stopped: "Interrupted write detected.",
      risk_if_ignored: "Hash chain corruption.",
      action_required: "Run `holocube ledger recover-tail` with Python.",
    });
  }
  const lines = raw.length === 0 ? [] : raw.slice(0, -1).split(/\r?\n/);
  const events = [];
  let prev = "GENESIS";
  for (let i = 0; i < lines.length; i += 1) {
    const ev = parseStrictJson(lines[i]);
    if (ev.seq !== i + 1 || ev.prev_entry_sha256 !== prev || ev.entry_sha256 !== computeEventSha256(ev)) {
      throw new NodeM1Error("LEDGER_HASH_CHAIN_CORRUPT", `Ledger chain mismatch at seq ${i + 1}.`, 10, {
        what_happened: `Ledger event #${i + 1} failed hash-chain verification.`,
        why_holocube_stopped: "Tampering or corruption detected.",
        risk_if_ignored: "Corrupt audit trail.",
        action_required: "Restore from verified Zone 4 backup.",
      });
    }
    prev = ev.entry_sha256;
    events.push(ev);
  }
  const statePath = path.join(ledgerDir, "ledger-state.json");
  const state = fs.existsSync(statePath) ? loadFileStrict(statePath) : {};
  return {
    event_count: events.length,
    last_seq: events.length ? events[events.length - 1].seq : 0,
    last_entry_sha256: prev,
    imported_snapshot_state: state.imported_snapshot_state || "NONE",
    events,
  };
}

const VALID_DEPTS = new Set([
  "system", "ceo", "planning", "resourcing", "design", "development",
  "qa", "deployment", "maintenance", "marketing", "secops", "todd", "arbitration",
]);

const VALID_EVENT_TYPES = new Set([
  "PROJECT_INITIALIZED", "WORKSPACE_REBOUND", "PROJECT_MIGRATED",
  "VERSION_REGISTERED", "VERSION_STATUS_CHANGED", "DECISION_RECORDED",
  "MILESTONE_RECORDED", "SRS_AMENDMENT_RECORDED", "SECURITY_EVENT_RECORDED",
  "MAINTENANCE_EVENT_RECORDED", "ARBITRATION_RECORDED", "BACKUP_CREATED",
  "BACKUP_TEST_RESTORED", "BACKUP_RESTORED", "BACKUP_PRUNED",
  "SNAPSHOT_IMPORTED_READONLY", "SNAPSHOT_RECONCILED", "LEDGER_TAIL_RECOVERED",
  "SIRRP_TX_COMPLETED", "SIRRP_TX_ABORTED", "SIRRP_TX_PAUSED",
  "SIRRP_TX_RECONCILED", "SIRRP_TX_ROLLED_BACK", "SIRRP_TX_RECOVERED",
  "SIRRP_TX_QUARANTINED", "RECOVERY_INSPECTION_RECORDED",
]);

function appendLedgerEvent(z3Dir, { worktree, versionId, actorDepartment, eventType, summary, payload = {}, eventId = null }) {
  if (!VALID_DEPTS.has(actorDepartment) || !VALID_EVENT_TYPES.has(eventType)) {
    throw new NodeM1Error(
      "LEDGER_EVENT_VALIDATION_FAILED",
      `Invalid actor_department (${actorDepartment}) or event_type (${eventType}).`,
      10,
      {
        what_happened: "The ledger event used an unrecognized department or event_type.",
        why_holocube_stopped: "Only canonical enum values from ledger-event.schema.json may be appended.",
        risk_if_ignored: "Python ledger verify would reject the invalid event.",
        action_required: "Use a valid department and event_type from ledger-event.schema.json.",
      }
    );
  }
  const ledgerDir = path.join(z3Dir, "ledger");
  const eventsPath = path.join(ledgerDir, "events.jsonl");
  const statePath = path.join(ledgerDir, "ledger-state.json");
  const binding = loadFileStrict(path.join(z3Dir, "project-binding.json"));
  const evId = eventId || `ev_${crypto.randomBytes(6).toString("hex")}`;

  return withLedgerLock(ledgerDir, worktree, () => {
    const ver = verifyLedgerDir(ledgerDir);
    if (ver.imported_snapshot_state === "READ_ONLY_PENDING_RECONCILIATION" && eventType !== "SNAPSHOT_RECONCILED") {
      throw new NodeM1Error("IMPORTED_SNAPSHOT_READONLY_LOCKED", "Imported snapshot is read-only until reconciled.", 30, {
        what_happened: "Ledger is locked pending snapshot reconciliation.",
        why_holocube_stopped: "Appends are blocked until reconciliation.",
        risk_if_ignored: "History divergence.",
        action_required: "Run `holocube ledger import-snapshot --reconcile-accept` with Python.",
      }, "BLOCKED");
    }
    for (const ex of ver.events) {
      if (ex.event_id === evId) return { deduplicated: true, event: ex };
    }
    const newEv = {
      event_schema_ver: "1.0",
      seq: ver.last_seq + 1,
      event_id: evId,
      timestamp_utc: utcNowIso(),
      project_id: binding.project_id,
      version_id: versionId,
      actor_department: actorDepartment,
      event_type: eventType,
      summary,
      payload,
      prev_entry_sha256: ver.last_entry_sha256,
    };
    newEv.entry_sha256 = computeEventSha256(newEv);

    const fd = fs.openSync(eventsPath, "a", 0o600);
    try {
      fs.writeSync(fd, Buffer.from(JSON.stringify(newEv) + "\n", "utf8"));
      fs.fsyncSync(fd);
    } finally {
      fs.closeSync(fd);
    }
    const post = verifyLedgerDir(ledgerDir);
    const oldState = fs.existsSync(statePath) ? loadFileStrict(statePath) : {};
    const nextState = {
      schema_version: "1.0",
      project_id: binding.project_id,
      rev: Number(oldState.rev || 0) + 1,
      last_seq: post.last_seq,
      last_event_id: post.events[post.events.length - 1].event_id,
      last_entry_sha256: post.last_entry_sha256,
      imported_snapshot_state: ver.imported_snapshot_state,
      updated_utc: utcNowIso(),
    };
    safeWriteBytes(statePath, Buffer.from(JSON.stringify(nextState, null, 2) + "\n", "utf8"));
    return { deduplicated: false, event: newEv };
  });
}

function setReadonlyTree(root) {
  if (!fs.existsSync(root)) return;
  for (const ent of fs.readdirSync(root, { withFileTypes: true })) {
    const p = path.join(root, ent.name);
    if (ent.isDirectory()) setReadonlyTree(p);
    else fs.chmodSync(p, 0o444);
  }
}

function clearReadonlyTree(root) {
  if (!fs.existsSync(root)) return;
  for (const ent of fs.readdirSync(root, { withFileTypes: true })) {
    const p = path.join(root, ent.name);
    if (ent.isDirectory()) clearReadonlyTree(p);
    else fs.chmodSync(p, 0o644);
  }
}

function checkSnapshotDivergence(snapDir) {
  const metaPath = path.join(snapDir, ".snapshot-meta.json");
  if (!fs.existsSync(snapDir) || fs.readdirSync(snapDir).length === 0) return [false, []];
  if (!fs.existsSync(metaPath)) return [true, ["MISSING:.snapshot-meta.json"]];
  const meta = loadFileStrict(metaPath);
  const diff = [];
  for (const [rel, exp] of Object.entries(meta.file_hashes || {})) {
    const fp = path.join(snapDir, rel);
    if (!fs.existsSync(fp)) diff.push(`MISSING:${rel}`);
    else if (sha256File(fp) !== exp) diff.push(`MODIFIED:${rel}`);
  }
  return [diff.length > 0, diff];
}

function syncSnapshot(z3Dir, pdir) {
  const snapDir = path.join(pdir, ".holocube", "ledger-snapshot");
  const [diverged, diff] = checkSnapshotDivergence(snapDir);
  if (diverged) {
    throw new NodeM1Error("SNAPSHOT_DIVERGENCE_DETECTED", `Portable snapshot diverged: ${diff.join(", ")}`, 20, {
      what_happened: "Files in .holocube/ledger-snapshot/ were modified manually.",
      why_holocube_stopped: "Refusing silent overwrite of diverged snapshot.",
      risk_if_ignored: "Loss of manual edits or hidden tampering.",
      action_required: "Run `holocube ledger sync --quarantine-diverged` with Python.",
    }, "BLOCKED");
  }
  const ledgerDir = path.join(z3Dir, "ledger");
  const ver = verifyLedgerDir(ledgerDir);
  const state = loadFileStrict(path.join(ledgerDir, "ledger-state.json"));
  clearReadonlyTree(snapDir);
  fs.rmSync(snapDir, { recursive: true, force: true });
  fs.mkdirSync(snapDir, { recursive: true });
  const evBuf = fs.readFileSync(path.join(ledgerDir, "events.jsonl"));
  safeWriteBytes(path.join(snapDir, "events.snapshot.jsonl"), evBuf);
  const meta = {
    snapshot_schema_version: "1.0",
    project_id: state.project_id,
    source_rev: state.rev,
    last_seq: ver.last_seq,
    last_entry_sha256: ver.last_entry_sha256,
    read_only: true,
    synced_utc: utcNowIso(),
    file_hashes: { "events.snapshot.jsonl": sha256Bytes(evBuf) },
  };
  safeWriteBytes(path.join(snapDir, ".snapshot-meta.json"), Buffer.from(JSON.stringify(meta, null, 2) + "\n", "utf8"));
  setReadonlyTree(snapDir);
  return { snapshot_dir: snapDir, source_rev: meta.source_rev, last_seq: meta.last_seq, read_only: true };
}

function sanitizeProjectFiles(pdir) {
  const excludedDirs = new Set([".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build", "target"]);
  const denyExts = new Set([".pem", ".key", ".pfx", ".p12", ".kdbx"]);
  const denyNames = new Set([".npmrc", ".pypirc", ".netrc", "credentials.json"]);
  const allowEnv = new Set([".env.example", ".env.sample", ".env.template"]);
  const copied = [];
  const audit = [];
  let excluded = 0;
  let redacted = 0;
  let quarantined = 0;

  function walk(dir, relPrefix) {
    for (const ent of fs.readdirSync(dir, { withFileTypes: true }).sort((a, b) => a.name.localeCompare(b.name))) {
      const full = path.join(dir, ent.name);
      const rel = relPrefix ? `${relPrefix}/${ent.name}` : ent.name;
      if (ent.isSymbolicLink()) {
        excluded += 1;
        audit.push({ rel_path: rel, layer: 2, action: "EXCLUDED_SYMLINK", rule_id: "SYMLINK_EXCLUDED" });
        continue;
      }
      if (ent.isDirectory()) {
        if (excludedDirs.has(ent.name) || rel === ".holocube/runtime") {
          excluded += 1;
          audit.push({ rel_path: `${rel}/`, layer: 2, action: "EXCLUDED_DIR", rule_id: `CACHE_OR_RUNTIME:${ent.name}` });
          continue;
        }
        walk(full, rel);
        continue;
      }
      const low = ent.name.toLowerCase();
      if ((low === ".env" || (low.startsWith(".env.") && !allowEnv.has(low))) || denyNames.has(low) || denyExts.has(path.extname(low))) {
        excluded += 1;
        audit.push({ rel_path: rel, layer: 1, action: "EXCLUDED_SECRET_DENYLIST", rule_id: `DENYLIST:${ent.name}` });
        continue;
      }
      const raw = fs.readFileSync(full);
      const txt = raw.toString("utf8");
      if (/-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----/.test(txt)) {
        quarantined += 1;
        audit.push({ rel_path: rel, layer: 5, action: "QUARANTINED_OMITTED", rule_id: "PEM_PRIVATE_KEY_FAIL_CLOSED" });
        continue;
      }
      if (path.extname(low) === ".json") {
        let mod = txt.replace(
          /("(?:[^"]*(?:password|secret|api_key|access_token|private_key|client_secret|db_url)[^"]*)"\s*:\s*")([^"]+)(")/gi,
          "$1[REDACTED_BY_HOLOCUBE:REDACT_JSON_SECRET_KEY]$3"
        );
        mod = mod.replace(/([a-zA-Z][a-zA-Z0-9+.-]*:\/\/[^:\s/@"']+:)([^@\s"']+)(@[^\s"']+)/g, "$1[REDACTED_BY_HOLOCUBE:REDACT_URI_PASSWORD]$3");
        if (mod !== txt) {
          redacted += 1;
          audit.push({ rel_path: rel, layer: 4, action: "REDACTED_IN_BACKUP_ONLY", rule_id: "REDACT_JSON_SECRET_KEY" });
          copied.push([rel, Buffer.from(mod, "utf8")]);
          continue;
        }
      }
      copied.push([rel, raw]);
    }
  }
  walk(pdir, "");
  return { copied, audit, excluded, redacted, quarantined };
}

export function runM1Tier0({ command, subcommand, flags, repoRoot }) {
  const hcHome = resolveHolocubeHome(flags.holocubeHome);
  const projectDir = checkReparseAndEngineGuard(flags.projectDir || ".", true);
  const coreVer = loadFileStrict(path.join(repoRoot, "core", "version.json")).engine_version;

  if (command === "project" && subcommand === "init") {
    const hcDir = path.join(projectDir, ".holocube");
    const pj = path.join(hcDir, "project.json");
    if (fs.existsSync(pj)) {
      throw new NodeM1Error("PROJECT_ALREADY_INITIALIZED", `Already initialized at ${pj}.`, 20, {
        what_happened: "This directory already has .holocube/project.json.",
        why_holocube_stopped: "Refusing duplicate initialization.",
        risk_if_ignored: "Duplicate project IDs.",
        action_required: "Use `project status` or `project attach`.",
      });
    }
    const zones = ensureGlobalZones(hcHome);
    const name = flags.name || path.basename(projectDir);
    const slug = slugify(name);
    const projectId = `hc_proj_${crypto.randomBytes(8).toString("hex")}`;
    const verLabel = flags.versionLabel || "1.0";
    const versionId = `hc_ver_${verLabel.toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_|_$/g, "") || "v1"}_${crypto.randomBytes(4).toString("hex")}`;
    const now = utcNowIso();
    for (const d of ["docs", "specs", "handovers/outbound", "handovers/inbound", "development", "qa/reports", "qa/evidence", "deployment", "maintenance", "emergency", "security", "runtime/journals", "runtime/locks", "runtime/stash", "ledger-snapshot"]) {
      fs.mkdirSync(path.join(hcDir, d), { recursive: true });
    }
    const meta = {
      schema_version: "1.0",
      project_id: projectId,
      project_slug: slug,
      project_name: name,
      version_id: versionId,
      version_label: verLabel,
      parent_version_id: null,
      version_status: "active",
      inherit_prior_decisions_by_default: false,
      inherited_decision_ids: [],
      classification: flags.classification || "TBD",
      approval_mode: "Standard",
      initialized_core_version: coreVer,
      created_utc: now,
      updated_utc: now,
    };
    safeWriteBytes(pj, Buffer.from(JSON.stringify(meta, null, 2) + "\n", "utf8"));
    safeWriteBytes(path.join(hcDir, ".gitignore"), Buffer.from("runtime/\n*.secret.local\n", "utf8"));
    safeWriteBytes(path.join(hcDir, "PROJECT-SUMMARY.md"), Buffer.from(`# Project Summary — ${name}\n\n- **Project ID:** \`${projectId}\`\n`, "utf8"));
    safeWriteBytes(path.join(hcDir, "VERSION-HISTORY.md"), Buffer.from(`# Version History — ${name} v${verLabel}\n`, "utf8"));

    const z3 = path.join(zones.projects, `${slug}--${projectId}`);
    const ledgerDir = path.join(z3, "ledger");
    fs.mkdirSync(ledgerDir, { recursive: true });
    safeWriteBytes(path.join(z3, "project-binding.json"), Buffer.from(JSON.stringify({ schema_version: "1.0", project_id: projectId, project_slug: slug, project_name: name, bound_worktrees: [projectDir], created_utc: now, updated_utc: now }, null, 2) + "\n", "utf8"));
    safeWriteBytes(path.join(ledgerDir, "events.jsonl"), Buffer.from("", "utf8"));
    safeWriteBytes(path.join(ledgerDir, "ledger-state.json"), Buffer.from(JSON.stringify({ schema_version: "1.0", project_id: projectId, rev: 0, last_seq: 0, last_event_id: null, last_entry_sha256: "GENESIS", imported_snapshot_state: "NONE", updated_utc: now }, null, 2) + "\n", "utf8"));

    appendLedgerEvent(z3, { worktree: projectDir, versionId, actorDepartment: "system", eventType: "PROJECT_INITIALIZED", summary: `Initialized project '${name}' (${projectId}).`, payload: { project_slug: slug } });
    appendLedgerEvent(z3, { worktree: projectDir, versionId, actorDepartment: "system", eventType: "VERSION_REGISTERED", summary: `Registered major version '${verLabel}' (${versionId}).`, payload: { version_id: versionId, version_label: verLabel, parent_version_id: null, version_status: "active", inherited_decision_ids: [] } });
    syncSnapshot(z3, projectDir);
    return { project_dir: projectDir, holocube_home: zones.home, project_id: projectId, project_slug: slug, version_id: versionId, version_label: verLabel, zone3_dir: z3 };
  }

  const meta = loadFileStrict(path.join(projectDir, ".holocube", "project.json"));
  const zones = ensureGlobalZones(hcHome);
  const z3 = path.join(zones.projects, `${meta.project_slug}--${meta.project_id}`);
  const z4 = path.join(zones.backups, `${meta.project_slug}--${meta.project_id}`);

  if (command === "project" && subcommand === "status") {
    const ver = fs.existsSync(path.join(z3, "ledger", "events.jsonl")) ? verifyLedgerDir(path.join(z3, "ledger")) : null;
    const [diverged, diff] = checkSnapshotDivergence(path.join(projectDir, ".holocube", "ledger-snapshot"));
    return { project_dir: projectDir, holocube_home: zones.home, project_identity: meta, zone3_present: fs.existsSync(z3), ledger_verified: Boolean(ver), ledger_event_count: ver ? ver.event_count : 0, snapshot_diverged: diverged, snapshot_diff_items: diff };
  }

  if (command === "project" && subcommand === "attach") {
    if (fs.existsSync(path.join(z3, "project-binding.json"))) {
      const ev = appendLedgerEvent(z3, { worktree: projectDir, versionId: meta.version_id, actorDepartment: "system", eventType: "WORKSPACE_REBOUND", summary: `Bound workspace '${projectDir}'.`, payload: { worktree: projectDir } });
      return { rebind_mode: "EXISTING_ZONE3_REBOUND", project_id: meta.project_id, zone3_dir: z3, event_seq: ev.event.seq };
    }
    throw new NodeM1Error("CAPABILITY_UNAVAILABLE_IN_FALLBACK", "Fresh-machine snapshot hydration requires Python.", 78, {
      what_happened: "No existing Zone 3 ledger was found on this host.",
      why_holocube_stopped: "Fresh-machine snapshot import requires the primary Python engine.",
      risk_if_ignored: "Unverified snapshot state.",
      action_required: "Run `holocube project attach` with Python >= 3.11.",
    }, "BLOCKED");
  }

  if (command === "ledger" && subcommand === "append") {
    const pl = flags.payloadJson ? parseStrictJson(flags.payloadJson) : {};
    return appendLedgerEvent(z3, {
      worktree: projectDir,
      versionId: meta.version_id,
      actorDepartment: flags.dept,
      eventType: flags.eventType,
      summary: flags.summary,
      payload: pl,
      eventId: flags.eventId || null,
    });
  }

  if (command === "ledger" && subcommand === "verify") {
    const v = verifyLedgerDir(path.join(z3, "ledger"));
    return { event_count: v.event_count, last_seq: v.last_seq, last_entry_sha256: v.last_entry_sha256, imported_snapshot_state: v.imported_snapshot_state };
  }

  if (command === "ledger" && subcommand === "sync") {
    return syncSnapshot(z3, projectDir);
  }

  if (command === "backup" && subcommand === "create") {
    const snapshotsDir = path.join(z4, "snapshots");
    const stagingRoot = path.join(z4, ".staging");
    fs.mkdirSync(snapshotsDir, { recursive: true });
    fs.mkdirSync(stagingRoot, { recursive: true });
    const catPath = path.join(z4, "backup-catalog.json");
    const catalog = fs.existsSync(catPath)
      ? loadFileStrict(catPath)
      : { catalog_schema_version: "1.0", project_id: meta.project_id, last_manifest_sha256: "GENESIS", snapshots: [], prune_audit_log: [] };
    if (flags.idempotencyKey) {
      const hit = catalog.snapshots.find((s) => s.idempotency_key === flags.idempotencyKey);
      if (hit) return { deduplicated: true, snapshot_id: hit.snapshot_id, manifest_sha256: hit.manifest_sha256, effective_assurance_level: hit.effective_assurance_level };
    }
    const snapId = `hc_snap_${utcNowIso().replace(/[-:]/g, "").toLowerCase()}_${crypto.randomBytes(4).toString("hex")}`;
    const stageDir = path.join(stagingRoot, `stage_${snapId}`);
    fs.mkdirSync(stageDir, { recursive: true });
    const san = sanitizeProjectFiles(projectDir);
    const fileEntries = [];
    for (const [rel, buf] of san.copied) {
      safeWriteBytes(path.join(stageDir, "files", rel), buf);
      fileEntries.push({ rel_path: rel, sha256: sha256Bytes(buf), size_bytes: buf.length });
    }
    const ledgerEntries = [];
    const evPath = path.join(z3, "ledger", "events.jsonl");
    if (fs.existsSync(evPath)) {
      const eb = fs.readFileSync(evPath);
      safeWriteBytes(path.join(stageDir, "umbrella-ledger", "events.jsonl"), eb);
      ledgerEntries.push({ rel_path: "events.jsonl", sha256: sha256Bytes(eb), size_bytes: eb.length });
    }
    safeWriteBytes(path.join(stageDir, "exclusions-and-redactions.json"), Buffer.from(JSON.stringify({ snapshot_id: snapId, entries: san.audit }, null, 2) + "\n", "utf8"));
    const body = {
      manifest_schema_version: "1.0",
      snapshot_id: snapId,
      project_id: meta.project_id,
      version_id: meta.version_id,
      version_label: meta.version_label,
      trigger: flags.trigger || "routine_pre_op",
      pinned: Boolean(flags.pin),
      initial_assurance_level: "SOURCE_RECOVERY_SNAPSHOT",
      created_utc: utcNowIso(),
      idempotency_key: flags.idempotencyKey || null,
      prev_manifest_sha256: catalog.last_manifest_sha256,
      files: fileEntries,
      ledger_files: ledgerEntries,
      git_bundle_included: false,
      git_bundle_sha256: null,
      git_bundle_omitted_reason: "Node Tier-0 omits git bundle",
      protection_summary: { excluded_count: san.excluded, redacted_count: san.redacted, quarantined_count: san.quarantined },
    };
    const manifest = { ...body, manifest_body_sha256: sha256Bytes(canonicalJsonBytes(body)) };
    const mBuf = Buffer.from(JSON.stringify(manifest, null, 2) + "\n", "utf8");
    safeWriteBytes(path.join(stageDir, "manifest.sha256.json"), mBuf);
    const finalSnap = path.join(snapshotsDir, snapId);
    fs.renameSync(stageDir, finalSnap);
    setReadonlyTree(finalSnap);
    const mSha = sha256Bytes(mBuf);
    catalog.last_manifest_sha256 = mSha;
    catalog.snapshots.push({ snapshot_id: snapId, manifest_sha256: mSha, prev_manifest_sha256: body.prev_manifest_sha256, trigger: body.trigger, pinned: body.pinned, effective_assurance_level: "SOURCE_RECOVERY_SNAPSHOT", created_utc: body.created_utc, idempotency_key: body.idempotency_key, restoration_test_evidence: null });
    safeWriteBytes(catPath, Buffer.from(JSON.stringify(catalog, null, 2) + "\n", "utf8"));
    return { deduplicated: false, snapshot_id: snapId, snapshot_dir: finalSnap, manifest_sha256: mSha, effective_assurance_level: "SOURCE_RECOVERY_SNAPSHOT", file_count: fileEntries.length };
  }

  if (command === "backup" && subcommand === "list") {
    const catPath = path.join(z4, "backup-catalog.json");
    const cat = fs.existsSync(catPath) ? loadFileStrict(catPath) : { last_manifest_sha256: "GENESIS", snapshots: [] };
    return { project_id: meta.project_id, zone4_dir: z4, last_manifest_sha256: cat.last_manifest_sha256, snapshots: cat.snapshots };
  }

  if (command === "backup" && (subcommand === "verify" || subcommand === "anchor")) {
    const cat = loadFileStrict(path.join(z4, "backup-catalog.json"));
    const verifiedIds = [];
    for (const entry of cat.snapshots) {
      const sdir = path.join(z4, "snapshots", entry.snapshot_id);
      const mRaw = fs.readFileSync(path.join(sdir, "manifest.sha256.json"));
      if (sha256Bytes(mRaw) !== entry.manifest_sha256) {
        throw new NodeM1Error("BACKUP_INTEGRITY_FAILED", `Manifest hash mismatch on ${entry.snapshot_id}.`, 10, {
          what_happened: "Backup manifest hash mismatch.",
          why_holocube_stopped: "Corruption or tampering detected.",
          risk_if_ignored: "Unsafe restoration.",
          action_required: "Use another verified backup.",
        });
      }
      const man = parseStrictJson(mRaw.toString("utf8"));
      for (const fe of man.files) {
        if (sha256File(path.join(sdir, "files", fe.rel_path)) !== fe.sha256) {
          throw new NodeM1Error("BACKUP_INTEGRITY_FAILED", `File hash mismatch: ${fe.rel_path}.`, 10, {
            what_happened: `File '${fe.rel_path}' failed SHA-256 verification.`,
            why_holocube_stopped: "Backup corruption detected.",
            risk_if_ignored: "Corrupt restore.",
            action_required: "Use another verified backup.",
          });
        }
      }
      verifiedIds.push(entry.snapshot_id);
    }
    if (subcommand === "anchor") {
      const target = path.resolve(flags.exportPath);
      const anchor = {
        anchor_schema_version: "1.0",
        project_id: meta.project_id,
        project_slug: meta.project_slug,
        last_manifest_sha256: cat.last_manifest_sha256,
        verified_snapshot_count: verifiedIds.length,
        latest_snapshot_id: verifiedIds[verifiedIds.length - 1],
        exported_utc: utcNowIso(),
      };
      safeWriteBytes(target, Buffer.from(JSON.stringify(anchor, null, 2) + "\n", "utf8"));
      return { anchor_file: target, anchor };
    }
    return { project_id: meta.project_id, verified_snapshots: verifiedIds, last_manifest_sha256: cat.last_manifest_sha256 };
  }

  throw new NodeM1Error("UNKNOWN_COMMAND", `Unknown subcommand '${command} ${subcommand}'.`, 10, {
    what_happened: "Unrecognized subcommand.",
    why_holocube_stopped: "Not defined in cli-contract.json.",
    risk_if_ignored: "None.",
    action_required: "Check cli-contract.json.",
  });
}
