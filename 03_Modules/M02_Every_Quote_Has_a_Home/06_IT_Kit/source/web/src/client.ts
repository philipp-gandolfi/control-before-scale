// Typed client for the quote API. The types come from the OpenAPI contract.
import type { components } from "./api-types";

type S = components["schemas"];
export type ContextOut = S["ContextOut"];
export type ProductOut = S["ProductOut"];
export type ChallengeOut = S["ChallengeOut"];
export type SessionOut = S["SessionOut"];
export type QuoteIn = S["QuoteIn"];
export type QuoteOut = S["QuoteOut"];
export type AcceptOut = S["AcceptOut"];
export type GuestAccessIn = S["GuestAccessIn"];
export type CustomerAccessIn = S["CustomerAccessIn"];

export type Transport = (input: string, init: RequestInit) => Promise<Response>;

export class ApiError extends Error {
  constructor(readonly status: number, readonly code: string, detail: string) {
    super(detail);
  }
}

export class QuoteClient {
  token: string | null = null;

  constructor(private readonly base: string, private readonly transport: Transport) {}

  private async send(method: "GET" | "POST", path: string, body?: unknown, key?: string): Promise<Response> {
    const headers: Record<string, string> = { Accept: "application/json" };
    if (body !== undefined) headers["Content-Type"] = "application/json";
    if (this.token) headers.Authorization = `Bearer ${this.token}`;
    if (key) headers["Idempotency-Key"] = key;
    let response: Response;
    try {
      response = await this.transport(this.base + path, {
        method,
        headers,
        body: body === undefined ? undefined : JSON.stringify(body),
      });
    } catch {
      throw new ApiError(0, "NETWORK", "We could not reach the server.");
    }
    if (!response.ok) {
      let code = `HTTP_${response.status}`;
      let detail = response.statusText;
      try {
        const data = (await response.json()) as { error?: string; detail?: string };
        code = data.error ?? code;
        detail = data.detail ?? detail;
      } catch {
        // The body was not JSON; keep the status line.
      }
      throw new ApiError(response.status, code, detail);
    }
    return response;
  }

  private async json<T>(method: "GET" | "POST", path: string, body?: unknown, key?: string): Promise<T> {
    const response = await this.send(method, path, body, key);
    return response.status === 204 ? (undefined as T) : ((await response.json()) as T);
  }

  context() {
    return this.json<ContextOut>("GET", "/context");
  }

  products() {
    return this.json<ProductOut[]>("GET", "/products");
  }

  accessCustomer(body: CustomerAccessIn) {
    return this.json<ChallengeOut>("POST", "/access/customer", body);
  }

  accessGuest(body: GuestAccessIn) {
    return this.json<ChallengeOut>("POST", "/access/guest", body);
  }

  verify(challenge_id: string, code: string) {
    return this.json<SessionOut>("POST", "/access/verify", { challenge_id, code });
  }

  logout() {
    return this.json<void>("POST", "/access/logout");
  }

  quote(body: QuoteIn, key: string) {
    return this.json<QuoteOut>("POST", "/quotes", body, key);
  }

  reoffer(reference: string, body: QuoteIn, key: string) {
    return this.json<QuoteOut>("POST", `/quotes/${encodeURIComponent(reference)}/reoffer`, body, key);
  }

  view(reference: string) {
    return this.json<QuoteOut>("GET", `/quotes/${encodeURIComponent(reference)}`);
  }

  accept(reference: string, purchase_order: string | null, key: string) {
    return this.json<AcceptOut>("POST", `/quotes/${encodeURIComponent(reference)}/accept`, { purchase_order }, key);
  }

  async document(reference: string): Promise<Blob> {
    const response = await this.send("GET", `/quotes/${encodeURIComponent(reference)}/document`);
    return response.blob();
  }
}
