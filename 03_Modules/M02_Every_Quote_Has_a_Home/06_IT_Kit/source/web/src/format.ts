// Formatting and safe HTML for the form.

const ENTITIES: Record<string, string> = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };

export class Html {
  constructor(readonly value: string) {}
}

export const raw = (value: string) => new Html(value);

const piece = (value: unknown): string => {
  if (value instanceof Html) return value.value;
  if (Array.isArray(value)) return value.map(piece).join("");
  if (value === false || value === null || value === undefined) return "";
  return String(value).replace(/[&<>"']/g, (char) => ENTITIES[char]);
};

// Every interpolated value is escaped unless it is already Html.
export function html(strings: TemplateStringsArray, ...values: unknown[]): Html {
  let out = strings[0];
  values.forEach((value, index) => {
    out += piece(value) + strings[index + 1];
  });
  return new Html(out);
}

export function money(currency: string, minor: number | null | undefined): string {
  if (minor === null || minor === undefined) return "";
  return new Intl.NumberFormat("en-US", { style: "currency", currency }).format(minor / 100);
}

const parts = (iso: string) => iso.split("-").map(Number) as [number, number, number];

export function day(iso: string): string {
  const [year, month, date] = parts(iso);
  return new Intl.DateTimeFormat("en-US", { dateStyle: "medium", timeZone: "UTC" }).format(
    new Date(Date.UTC(year, month - 1, date)),
  );
}

// dateStyle cannot be combined with timeZoneName, so the parts are named one by one.
export function moment(iso: string): string {
  return new Intl.DateTimeFormat("en-US", {
    year: "numeric", month: "short", day: "numeric", hour: "numeric", minute: "2-digit", timeZoneName: "short",
  }).format(new Date(iso));
}

export function addDays(iso: string, days: number): string {
  const [year, month, date] = parts(iso);
  return new Date(Date.UTC(year, month - 1, date + days)).toISOString().slice(0, 10);
}

export function newKey(): string {
  const source: Crypto = globalThis.crypto;
  if (typeof source.randomUUID === "function") return source.randomUUID();
  const bytes = source.getRandomValues(new Uint8Array(16));
  return Array.from(bytes, (byte: number) => byte.toString(16).padStart(2, "0")).join("");
}
