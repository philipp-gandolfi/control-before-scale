/**
 * Who Decides Next? Roster check for Excel, as an Office Script.
 *
 * Reads the sheet "Roster" with the headers of Roster_Blank.csv
 * (Mandate, Scope, Primary, Deputy, Limit, Review, Critical) and writes the
 * findings to a sheet "Roster check". The rules are the same as
 * who_decides.roster.check_rows in the Python reference implementation;
 * tests/test_office_script.py keeps the two in step.
 *
 * MODEL tool for the pilot. It reads and writes this workbook only.
 */

interface RosterRow {
  mandate: string;
  scope: string;
  primary: string;
  deputy: string;
  limit: string;
  review: string;
  critical: string;
}

interface Finding {
  row: number;
  code: string;
  message: string;
}

interface Pair {
  a: string;
  b: string;
  why: string;
}

const LIMIT_KINDS: string[] = [
  "ACCOUNT_OWNER", "COMMERCIAL_DUTY_OWNER", "PRICING_APPROVER", "SHIPMENT_OWNER",
  "DUTY_LEAD", "DESK_LEAD", "FINANCE_RELEASE", "BRANCH_OPERATIONS",
];

const INCOMPATIBLE: Pair[] = [
  { a: "QUOTE_AUTHOR", b: "PRICING_APPROVER", why: "No one approves the exception on a quote they wrote." },
  { a: "SHIPMENT_OWNER", b: "FINANCE_RELEASE", why: "The operator of the file does not release its invoice." },
  { a: "SHIPMENT_OWNER", b: "TRADE_RELEASE", why: "A regulated release stays with the authorized route, not the colleague who knows the broker." },
];

function isoDay(text: string): string | null {
  if (!/^[0-9]{4}-[0-9]{2}-[0-9]{2}$/.test(text)) {
    return null;
  }
  const parsed = new Date(text + "T00:00:00Z");
  if (isNaN(parsed.getTime()) || parsed.toISOString().slice(0, 10) !== text) {
    return null;
  }
  return text;
}

function checkRows(rows: RosterRow[], today: string, incompatible: Pair[]): Finding[] {
  const findings: Finding[] = [];
  const add = (row: number, code: string, message: string): void => {
    findings.push({ row: row, code: code, message: message });
  };
  const held: { [person: string]: string[] } = {};
  const desksWithOwner: string[] = [];
  const desksWithDuty: string[] = [];
  rows.forEach((raw: RosterRow, index: number) => {
    const number = index + 1;
    const kind = (raw.mandate || "").trim();
    const scope = (raw.scope || "").trim();
    const primary = (raw.primary || "").trim();
    const deputy = (raw.deputy || "").trim();
    const limit = (raw.limit || "").trim();
    const review = (raw.review || "").trim();
    const critical = ["yes", "true"].includes((raw.critical || "").trim().toLowerCase());
    if (!primary) {
      add(number, "PRIMARY_MISSING", `${kind} ${scope}: name the primary`);
    }
    if (critical && !deputy) {
      add(number, "DEPUTY_MISSING", `${kind} ${scope}: a critical mandate needs a deputy`);
    }
    if (primary && primary === deputy) {
      add(number, "SAME_PERSON", `${kind} ${scope}: primary and deputy must differ`);
    }
    if (LIMIT_KINDS.indexOf(kind) >= 0 && !limit) {
      add(number, "LIMIT_MISSING", `${kind} ${scope}: enter the numeric limit`);
    }
    if (limit && !/^[0-9]+$/.test(limit.split(",").join(""))) {
      add(number, "LIMIT_INVALID", `${kind} ${scope}: limit must be a whole number of dollars`);
    }
    if (!review) {
      add(number, "REVIEW_MISSING", `${kind} ${scope}: enter a review date`);
    } else {
      const day = isoDay(review);
      if (day === null) {
        add(number, "REVIEW_INVALID", `${kind} ${scope}: review date must be YYYY-MM-DD`);
      } else if (day < today) {
        add(number, "REVIEW_PAST", `${kind} ${scope}: review date has passed`);
      }
    }
    [primary, deputy].forEach((person: string) => {
      if (person) {
        if (!held[person]) {
          held[person] = [];
        }
        if (held[person].indexOf(kind) < 0) {
          held[person].push(kind);
        }
      }
    });
    if (kind === "SHIPMENT_OWNER" && desksWithOwner.indexOf(scope) < 0) {
      desksWithOwner.push(scope);
    }
    if (kind === "DUTY_LEAD" && primary && deputy && desksWithDuty.indexOf(scope) < 0) {
      desksWithDuty.push(scope);
    }
  });
  Object.keys(held).sort().forEach((person: string) => {
    incompatible.forEach((pair: Pair) => {
      if (held[person].indexOf(pair.a) >= 0 && held[person].indexOf(pair.b) >= 0) {
        add(0, "INCOMPATIBLE", `${person} holds ${pair.a} and ${pair.b}: ${pair.why}`);
      }
    });
  });
  desksWithOwner
    .filter((desk: string) => desksWithDuty.indexOf(desk) < 0)
    .sort()
    .forEach((desk: string) => {
      add(0, "NO_DUTY_COVER", `${desk}: no Duty Lead with a deputy`);
    });
  return findings;
}

function cellText(value: string | number | boolean, column: string = ""): string {
  if (typeof value === "boolean") {
    // A ticked Critical box arrives as true; the check reads yes or no.
    return column === "Critical" ? (value ? "yes" : "no") : String(value);
  }
  if (typeof value === "number") {
    // Only the Review column holds a date. Excel stores it as a serial number; 25569 is Jan. 1, 1970.
    // A limit such as 25000 stays a number.
    if (column === "Review" && value > 20000 && value < 80000 && Math.floor(value) === value) {
      return new Date(Math.round((value - 25569) * 86400 * 1000)).toISOString().slice(0, 10);
    }
    return String(value);
  }
  return String(value);
}

function main(workbook: ExcelScript.Workbook) {
  const sheet = workbook.getWorksheet("Roster");
  if (!sheet) {
    throw new Error("Add a sheet named Roster with the headers of Roster_Blank.csv.");
  }
  const values = sheet.getUsedRange().getValues() as (string | number | boolean)[][];
  const header = values[0].map((v) => String(v).trim());
  const column = (name: string): number => header.indexOf(name);
  const read = (row: (string | number | boolean)[], name: string): string =>
    column(name) >= 0 ? cellText(row[column(name)], name) : "";
  const rows: RosterRow[] = values.slice(1).map((row) => ({
    mandate: read(row, "Mandate"),
    scope: read(row, "Scope"),
    primary: read(row, "Primary"),
    deputy: read(row, "Deputy"),
    limit: read(row, "Limit"),
    review: read(row, "Review"),
    critical: read(row, "Critical"),
  }));
  const today = new Date().toISOString().slice(0, 10);
  const findings = checkRows(rows, today, INCOMPATIBLE);
  const existing = workbook.getWorksheet("Roster check");
  if (existing) {
    existing.delete();
  }
  const out = workbook.addWorksheet("Roster check");
  const data: (string | number)[][] = [["Row", "Code", "Message"]];
  findings.forEach((f) => data.push([f.row, f.code, f.message]));
  data.push(["", "", `${findings.length} finding(s)`]);
  out.getRangeByIndexes(0, 0, data.length, 3).setValues(data);
  out.activate();
}
