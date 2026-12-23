// Pure Node.js built-in RFC-8259 strict JSON parser rejecting duplicate keys at any depth.

import fs from "node:fs";

export class StrictJsonError extends Error {
  constructor(errorCode, message, ceoBrief) {
    super(message);
    this.errorCode = errorCode;
    this.exitCode = 10;
    this.ceoBrief = ceoBrief;
  }
}

function makeSyntaxErr(message) {
  return new StrictJsonError("INVALID_JSON_SYNTAX", message, {
    what_happened: "The JSON text is malformed or violates strict RFC-8259 syntax.",
    why_holocube_stopped: "Holocube cannot safely read truncated, BOM-prefixed, or malformed JSON.",
    risk_if_ignored: "Incomplete handovers or broken configurations could silently corrupt state.",
    action_required: "Fix the JSON syntax error (or request a Handover Repair Prompt if truncated).",
  });
}

function makeDupErr(key, path) {
  return new StrictJsonError("DUPLICATE_JSON_KEY", `Duplicate JSON object key '${key}' at ${path} is forbidden.`, {
    what_happened: `The JSON document repeated the key '${key}' inside the same object (${path}).`,
    why_holocube_stopped: "Duplicate keys cause standard JSON.parse() to silently overwrite earlier values.",
    risk_if_ignored: "Critical metadata such as attachment attestations or permissions could be silently replaced.",
    action_required: `Remove or rename the duplicate '${key}' entry and re-run validation.`,
  });
}

export function parseStrictJson(raw) {
  if (typeof raw !== "string") {
    throw makeSyntaxErr("JSON input must be a UTF-8 string.");
  }
  if (raw.startsWith("\uFEFF")) {
    throw makeSyntaxErr("UTF-8 BOM (U+FEFF) is not permitted in strict RFC-8259 JSON.");
  }

  let pos = 0;
  const len = raw.length;

  function skipWs() {
    while (pos < len) {
      const ch = raw.charCodeAt(pos);
      if (ch === 0x20 || ch === 0x09 || ch === 0x0a || ch === 0x0d) {
        pos += 1;
      } else {
        break;
      }
    }
  }

  function parseString() {
    if (raw.charCodeAt(pos) !== 0x22) {
      throw makeSyntaxErr(`Expected '"' at index ${pos}.`);
    }
    pos += 1;
    let out = "";
    while (pos < len) {
      const code = raw.charCodeAt(pos);
      if (code === 0x22) {
        pos += 1;
        return out;
      }
      if (code < 0x20) {
        throw makeSyntaxErr(`Unescaped control character in string at index ${pos}.`);
      }
      if (code === 0x5c) {
        pos += 1;
        if (pos >= len) throw makeSyntaxErr("Unterminated escape sequence.");
        const esc = raw[pos];
        pos += 1;
        switch (esc) {
          case '"': out += '"'; break;
          case "\\": out += "\\"; break;
          case "/": out += "/"; break;
          case "b": out += "\b"; break;
          case "f": out += "\f"; break;
          case "n": out += "\n"; break;
          case "r": out += "\r"; break;
          case "t": out += "\t"; break;
          case "u": {
            const hex = raw.slice(pos, pos + 4);
            if (!/^[0-9a-fA-F]{4}$/.test(hex)) {
              throw makeSyntaxErr(`Invalid \\uXXXX escape at index ${pos}.`);
            }
            out += String.fromCharCode(parseInt(hex, 16));
            pos += 4;
            break;
          }
          default:
            throw makeSyntaxErr(`Invalid escape '\\${esc}' at index ${pos - 1}.`);
        }
      } else {
        out += raw[pos];
        pos += 1;
      }
    }
    throw makeSyntaxErr("Unterminated JSON string.");
  }

  function parseNumber() {
    const start = pos;
    if (raw[pos] === "-") pos += 1;
    if (pos >= len) throw makeSyntaxErr(`Invalid number at index ${start}.`);
    if (raw[pos] === "0") {
      pos += 1;
      if (pos < len && raw[pos] >= "0" && raw[pos] <= "9") {
        throw makeSyntaxErr(`Leading zeros are forbidden in JSON numbers at index ${start}.`);
      }
    } else if (raw[pos] >= "1" && raw[pos] <= "9") {
      while (pos < len && raw[pos] >= "0" && raw[pos] <= "9") pos += 1;
    } else {
      throw makeSyntaxErr(`Invalid number at index ${start}.`);
    }
    if (pos < len && raw[pos] === ".") {
      pos += 1;
      if (pos >= len || raw[pos] < "0" || raw[pos] > "9") {
        throw makeSyntaxErr(`Invalid fraction in number at index ${start}.`);
      }
      while (pos < len && raw[pos] >= "0" && raw[pos] <= "9") pos += 1;
    }
    if (pos < len && (raw[pos] === "e" || raw[pos] === "E")) {
      pos += 1;
      if (pos < len && (raw[pos] === "+" || raw[pos] === "-")) pos += 1;
      if (pos >= len || raw[pos] < "0" || raw[pos] > "9") {
        throw makeSyntaxErr(`Invalid exponent in number at index ${start}.`);
      }
      while (pos < len && raw[pos] >= "0" && raw[pos] <= "9") pos += 1;
    }
    const num = Number(raw.slice(start, pos));
    if (!Number.isFinite(num)) {
      throw makeSyntaxErr(`Non-finite number at index ${start}.`);
    }
    return num;
  }

  function parseValue(path) {
    skipWs();
    if (pos >= len) throw makeSyntaxErr("Unexpected end of JSON input.");
    const ch = raw[pos];
    if (ch === "{") return parseObject(path);
    if (ch === "[") return parseArray(path);
    if (ch === '"') return parseString();
    if (ch === "-" || (ch >= "0" && ch <= "9")) return parseNumber();
    if (raw.startsWith("true", pos)) { pos += 4; return true; }
    if (raw.startsWith("false", pos)) { pos += 5; return false; }
    if (raw.startsWith("null", pos)) { pos += 4; return null; }
    throw makeSyntaxErr(`Unexpected token '${ch}' at index ${pos}.`);
  }

  function parseArray(path) {
    pos += 1;
    skipWs();
    const arr = [];
    if (pos < len && raw[pos] === "]") {
      pos += 1;
      return arr;
    }
    let idx = 0;
    while (true) {
      arr.push(parseValue(`${path}[${idx}]`));
      idx += 1;
      skipWs();
      if (pos >= len) throw makeSyntaxErr("Unterminated JSON array.");
      if (raw[pos] === "]") {
        pos += 1;
        return arr;
      }
      if (raw[pos] !== ",") {
        throw makeSyntaxErr(`Expected ',' or ']' in array at index ${pos}.`);
      }
      pos += 1;
    }
  }

  function parseObject(path) {
    pos += 1;
    skipWs();
    const obj = {};
    const seen = new Set();
    if (pos < len && raw[pos] === "}") {
      pos += 1;
      return obj;
    }
    while (true) {
      skipWs();
      if (pos >= len || raw[pos] !== '"') {
        throw makeSyntaxErr(`Expected string key in object at index ${pos}.`);
      }
      const key = parseString();
      if (seen.has(key)) {
        throw makeDupErr(key, path);
      }
      seen.add(key);
      skipWs();
      if (pos >= len || raw[pos] !== ":") {
        throw makeSyntaxErr(`Expected ':' after key '${key}' at index ${pos}.`);
      }
      pos += 1;
      const val = parseValue(`${path}.${key}`);
      Object.defineProperty(obj, key, {
        value: val,
        writable: true,
        enumerable: true,
        configurable: true,
      });
      skipWs();
      if (pos >= len) throw makeSyntaxErr("Unterminated JSON object.");
      if (raw[pos] === "}") {
        pos += 1;
        return obj;
      }
      if (raw[pos] !== ",") {
        throw makeSyntaxErr(`Expected ',' or '}' in object at index ${pos}.`);
      }
      pos += 1;
    }
  }

  const result = parseValue("$");
  skipWs();
  if (pos !== len) {
    throw makeSyntaxErr(`Unexpected trailing characters at index ${pos}.`);
  }
  return result;
}

export function loadFileStrict(filePath) {
  const raw = fs.readFileSync(filePath, "utf8");
  return parseStrictJson(raw);
}
