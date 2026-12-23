// Versioned 3-axis CLI output helper for Node.js Tier-0 fallback.

function utcNowIso() {
  return new Date().toISOString().replace(/\.\d{3}Z$/, "Z");
}

export function buildSuccess({ command, executionOutcome, verificationLevel, certificationStatus, data }) {
  return {
    cli_output_schema: "1.0",
    command,
    ok: true,
    exit_code: 0,
    runtime_used: `node-${process.versions.node}`,
    timestamp_utc: utcNowIso(),
    outcome: {
      execution_outcome: executionOutcome,
      verification_level: verificationLevel,
      certification_status: certificationStatus,
    },
    data,
    error: null,
  };
}

export function buildError({
  command,
  exitCode,
  errorCode,
  message,
  ceoBrief,
  executionOutcome = "FAILED",
  verificationLevel = "NOT_TESTED",
  certificationStatus = "NOT_APPLICABLE",
}) {
  return {
    cli_output_schema: "1.0",
    command,
    ok: false,
    exit_code: exitCode,
    runtime_used: `node-${process.versions.node}`,
    timestamp_utc: utcNowIso(),
    outcome: {
      execution_outcome: executionOutcome,
      verification_level: verificationLevel,
      certification_status: certificationStatus,
    },
    data: null,
    error: {
      error_code: errorCode,
      message,
      ceo_brief: ceoBrief,
    },
  };
}

export function emit(payload, asJson) {
  if (asJson) {
    process.stdout.write(`${JSON.stringify(payload, null, 2)}\n`);
    return;
  }
  if (payload.ok) {
    process.stdout.write(
      `[holocube:node-tier0] ${payload.command}: ok (execution=${payload.outcome.execution_outcome}, verification=${payload.outcome.verification_level})\n`
    );
    if (payload.data !== null) {
      process.stdout.write(`${JSON.stringify(payload.data, null, 2)}\n`);
    }
  } else {
    const err = payload.error;
    process.stderr.write(
      `[holocube:node-tier0] ERROR ${err.error_code} (exit ${payload.exit_code}): ${err.message}\n` +
        `  What happened: ${err.ceo_brief.what_happened}\n` +
        `  Why stopped:   ${err.ceo_brief.why_holocube_stopped}\n` +
        `  Risk:          ${err.ceo_brief.risk_if_ignored}\n` +
        `  Action needed: ${err.ceo_brief.action_required}\n`
    );
  }
}
