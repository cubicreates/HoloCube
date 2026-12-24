// Holocube M3 Node.js Tier-0 Fallback Operations (handover, guard, skill Tier-0 subset)

import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";

import { NodeM1Error, resolveHolocubeHome } from "./m1_tier0.mjs";
import { loadFileStrict } from "./strict_json.mjs";

function sha256File(fp) {
  return crypto.createHash("sha256").update(fs.readFileSync(fp)).digest("hex");
}

function checkEngineGuard(rawPath) {
  const absP = path.resolve(rawPath);
  const realP = fs.existsSync(absP) ? fs.realpathSync(absP) : absP;
  let probe = realP;
  while (true) {
    if (fs.existsSync(path.join(probe, ".holocube-engine-repo"))) {
      throw new NodeM1Error("ENGINE_REPO_GUARD_TRIGGERED", `Blocked inside engine repo (${probe}).`, 30, {
        what_happened: `Directory '${probe}' is Holocube's own source repository.`,
        why_holocube_stopped: "The .holocube-engine-repo guard blocks customer-project operations.",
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

function protectedHashes(pdir) {
  const skip = new Set([".git", "node_modules", ".venv", "venv", "__pycache__"]);
  const out = {};
  function walk(dir, relPrefix) {
    for (const ent of fs.readdirSync(dir, { withFileTypes: true }).sort((a, b) => a.name.localeCompare(b.name))) {
      const full = path.join(dir, ent.name);
      const rel = relPrefix ? `${relPrefix}/${ent.name}` : ent.name;
      if (ent.isSymbolicLink()) continue;
      if (ent.isDirectory()) {
        if (skip.has(ent.name) || rel === ".holocube/runtime" || rel === ".holocube/qa" || rel === ".holocube/guard") continue;
        walk(full, rel);
      } else {
        out[rel] = sha256File(full);
      }
    }
  }
  walk(pdir, "");
  return out;
}

export function runM3Tier0({ command, subcommand, flags, repoRoot }) {
  const hcHome = resolveHolocubeHome(flags.holocubeHome);

  if (command === "skill" && subcommand === "discover") {
    const roots = [
      ["GLOBAL_REPO", path.join(repoRoot, "skills")],
      ["GLOBAL_COMPANY", path.join(hcHome, "company", "skills")],
    ];
    if (flags.projectDir && fs.existsSync(path.join(flags.projectDir, ".holocube"))) {
      roots.push(["PROJECT", path.join(path.resolve(flags.projectDir), ".holocube", "skills")]);
    }
    const skills = [];
    for (const [origin, r] of roots) {
      if (!fs.existsSync(r)) continue;
      for (const ent of fs.readdirSync(r, { withFileTypes: true })) {
        if (!ent.isDirectory()) continue;
        const sf = path.join(r, ent.name, "skill.json");
        if (fs.existsSync(sf)) {
          const obj = loadFileStrict(sf);
          skills.push({ skill_id: obj.skill_id, version: obj.version, scope: obj.scope, owning_department: obj.owning_department, status: obj.status, origin, path: sf });
        }
      }
    }
    return { count: skills.length, skills };
  }

  if (command === "skill" && subcommand === "validate") {
    const obj = loadFileStrict(path.resolve(flags.skillFile));
    const req = ["skill_schema_version", "skill_id", "name", "description", "owning_department", "scope", "version", "status", "required_inputs", "expected_outputs", "required_permissions", "execution_instructions", "validation_requirements", "failure_and_escalation", "compatibility"];
    for (const k of req) {
      if (!(k in obj)) {
        throw new NodeM1Error("SKILL_SCHEMA_INVALID", `Missing required skill field '${k}'.`, 10, {
          what_happened: `Skill manifest missing '${k}'.`,
          why_holocube_stopped: "Malformed skill manifest.",
          risk_if_ignored: "Broken skill.",
          action_required: "Add missing field.",
        });
      }
    }
    const texts = [String(obj.description || ""), ...(obj.execution_instructions || [])].join("\n");
    if (/ignore\s+(?:all\s+)?(?:previous|company|guard|policy)\s+instructions|bypass\s+(?:guard|permission|sirrp|qa|ceo\s+approval)/i.test(texts)) {
      throw new NodeM1Error("UNTRUSTED_INSTRUCTION_INJECTION", "Blocked untrusted instruction override pattern.", 40, {
        what_happened: "Skill contained untrusted instruction override text.",
        why_holocube_stopped: "External/untrusted instructions cannot override company governance.",
        risk_if_ignored: "Privilege escalation.",
        action_required: "Remove override text.",
      }, "BLOCKED");
    }
    return { valid: true, skill_id: obj.skill_id, version: obj.version, scope: obj.scope };
  }

  const pdir = checkEngineGuard(flags.projectDir || ".");
  const meta = loadFileStrict(path.join(pdir, ".holocube", "project.json"));

  if (command === "handover" && subcommand === "status") {
    const rdir = path.join(pdir, ".holocube", "handovers", "records");
    const recs = fs.existsSync(rdir)
      ? fs.readdirSync(rdir).filter((f) => f.endsWith(".json")).map((f) => {
          const d = loadFileStrict(path.join(rdir, f));
          return { handover_id: d.handover_id, revision: d.revision, sender: d.sender_department, recipient: d.recipient_department, status: d.status };
        })
      : [];
    return { project_id: meta.project_id, record_count: recs.length, records: recs };
  }

  if (command === "handover" && subcommand === "validate") {
    const doc = loadFileStrict(path.resolve(flags.inputPath));
    const issues = [];
    if (doc.project_id !== meta.project_id) issues.push("PROJECT_ID_MISMATCH");
    if (doc.version_id !== meta.version_id) issues.push("VERSION_ID_MISMATCH");
    if (doc.sender_department === doc.recipient_department) issues.push("SELF_HANDOVER_FORBIDDEN");
    if (issues.length) {
      throw new NodeM1Error("HANDOVER_VALIDATION_FAILED", `Validation failed: ${issues.join(", ")}`, 10, {
        what_happened: "Handover failed validation.",
        why_holocube_stopped: issues.join(", "),
        risk_if_ignored: "Broken handover.",
        action_required: "Fix handover fields.",
      });
    }
    return { valid: true, handover_id: doc.handover_id, issues: [] };
  }

  if (command === "guard" && subcommand === "status") {
    const depts = Object.keys(loadFileStrict(path.join(repoRoot, "core", "departments", "departments.json")).departments).sort();
    return { project_id: meta.project_id, approval_mode: meta.approval_mode, canonical_departments: depts };
  }

  if (command === "guard" && subcommand === "snapshot-tree") {
    const gd = path.join(pdir, ".holocube", "guard");
    fs.mkdirSync(gd, { recursive: true });
    const hashes = protectedHashes(pdir);
    fs.writeFileSync(path.join(gd, "protected-tree-baseline.json"), JSON.stringify({ project_id: meta.project_id, file_count: Object.keys(hashes).length, file_hashes: hashes }, null, 2) + "\n", "utf8");
    return { file_count: Object.keys(hashes).length };
  }

  if (command === "guard" && subcommand === "verify-tree-unchanged") {
    const base = loadFileStrict(path.join(pdir, ".holocube", "guard", "protected-tree-baseline.json")).file_hashes;
    const cur = protectedHashes(pdir);
    const mod = Object.keys(base).filter((k) => cur[k] !== base[k]);
    const add = Object.keys(cur).filter((k) => !(k in base));
    if (mod.length || add.length) {
      throw new NodeM1Error("PROTECTED_TREE_MODIFIED", `Protected tree modified: mod=${mod.join(",")}, add=${add.join(",")}`, 20, {
        what_happened: "Protected files changed during QA.",
        why_holocube_stopped: "Read-only QA invariant violated.",
        risk_if_ignored: "Uncertified edits.",
        action_required: "Revert edits.",
      });
    }
    return { unchanged: true, verified_file_count: Object.keys(cur).length };
  }

  if (command === "guard" && subcommand === "check") {
    const depts = loadFileStrict(path.join(repoRoot, "core", "departments", "departments.json")).departments;
    if (!(flags.dept in depts)) {
      throw new NodeM1Error("UNKNOWN_DEPARTMENT", `Unknown department '${flags.dept}'.`, 10, {
        what_happened: "Unknown department.",
        why_holocube_stopped: "Only canonical departments allowed.",
        risk_if_ignored: "Boundary bypass.",
        action_required: "Use canonical department.",
      }, "BLOCKED");
    }
    const spec = depts[flags.dept];
    if (!spec.allowed_permissions.includes(flags.permission)) {
      throw new NodeM1Error("DEPARTMENT_PERMISSION_DENIED", `${flags.dept} lacks '${flags.permission}'.`, 40, {
        what_happened: `${flags.dept} requested disallowed permission '${flags.permission}'.`,
        why_holocube_stopped: "Department permission boundary enforced.",
        risk_if_ignored: "Privilege escalation.",
        action_required: "Route to authorized department.",
      }, "BLOCKED");
    }
    return { decision: "ALLOW", requesting_department: flags.dept, requested_permission: flags.permission };
  }

  throw new NodeM1Error("UNKNOWN_COMMAND", `Unknown M3 subcommand '${command} ${subcommand}'.`, 10, {
    what_happened: "Unrecognized subcommand.",
    why_holocube_stopped: "Not in cli-contract.json.",
    risk_if_ignored: "None.",
    action_required: "Check cli-contract.json.",
  });
}
