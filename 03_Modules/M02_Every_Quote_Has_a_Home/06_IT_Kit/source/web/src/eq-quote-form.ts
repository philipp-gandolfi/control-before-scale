// <eq-quote-form api-base="/api/v1"> · quote form for any website.
// Two doors: a customer code bound to an account, or a guest with a verified email.
import { AcceptOut, ApiError, ContextOut, ProductOut, QuoteClient, QuoteIn, QuoteOut, SessionOut, Transport } from "./client";
import { Html, addDays, day, html, moment, money, newKey, raw } from "./format";
import { STYLES } from "./styles";

type Step = "door" | "customer" | "guest" | "verify" | "request" | "result" | "accepted";
type Door = "customer" | "guest";

interface Draft {
  door: Door;
  customerCode: string;
  email: string;
  name: string;
  company: string;
  consent: boolean;
  website: string;
  code: string;
  product: string;
  pickup: string;
  serviceEnd: string;
  units: string;
  purchaseOrder: string;
}

const EMPTY: Draft = {
  door: "customer", customerCode: "", email: "", name: "", company: "", consent: false, website: "",
  code: "", product: "", pickup: "", serviceEnd: "", units: "1", purchaseOrder: "",
};

const MESSAGES: Record<string, string> = {
  NETWORK: "We could not reach Kinward Freight. Check your connection and try again.",
  RATE_LIMITED: "Too many attempts. Please wait a few minutes and try again.",
  ACCESS_DENIED: "That code did not work. Check the email or request a new code.",
  SESSION_REQUIRED: "Your session has ended. Please confirm your email address again.",
  NOT_FOUND: "We could not find this quote.",
};

const EMAIL = /^[^@\s]{1,64}@[^@\s]+\.[^@\s]+$/;

export class QuoteForm extends HTMLElement {
  transport: Transport = (input, init) => fetch(input, init);

  private readonly shadow: ShadowRoot;
  private client!: QuoteClient;
  private live!: HTMLElement;
  private stage!: HTMLElement;
  private step: Step = "door";
  private draft: Draft = { ...EMPTY };
  private errors: Partial<Record<keyof Draft, string>> = {};
  private alert = "";
  private busy = false;
  private challenge: string | null = null;
  private session: SessionOut | null = null;
  private context: ContextOut | null = null;
  private products: ProductOut[] = [];
  private quote: QuoteOut | null = null;
  private accepted: AcceptOut | null = null;
  private readonly keys = new Map<string, string>();
  private polls = 0;
  private timer: number | undefined;

  constructor() {
    super();
    this.shadow = this.attachShadow({ mode: "open" });
  }

  connectedCallback(): void {
    if (this.stage) return;
    const sheet = new CSSStyleSheet();
    sheet.replaceSync(STYLES);
    this.shadow.adoptedStyleSheets = [sheet];
    this.shadow.innerHTML = '<p class="sr-only" role="status" aria-live="polite"></p><div class="panel"></div>';
    this.live = this.shadow.querySelector('[role="status"]') as HTMLElement;
    this.stage = this.shadow.querySelector(".panel") as HTMLElement;
    this.client = new QuoteClient(this.getAttribute("api-base") ?? "/api/v1", (input, init) => this.transport(input, init));
    this.shadow.addEventListener("submit", (event) => {
      event.preventDefault();
      void this.submit((event.target as HTMLFormElement).dataset.form ?? "");
    });
    this.shadow.addEventListener("click", (event) => {
      const button = (event.target as Element).closest<HTMLElement>("[data-action]");
      if (button) void this.act(button.dataset.action ?? "");
    });
    const sync = (event: Event) => this.sync(event.target as HTMLInputElement);
    this.shadow.addEventListener("input", sync);
    this.shadow.addEventListener("change", sync);
    this.render(false);
  }

  disconnectedCallback(): void {
    window.clearTimeout(this.timer);
  }

  // ---- events --------------------------------------------------------------------

  private sync(target: HTMLInputElement): void {
    const name = target.name as keyof Draft;
    if (!(name in this.draft)) return;
    if (name === "consent") this.draft.consent = target.checked;
    else (this.draft[name] as string) = target.value;
    if (name === "product") this.updateProduct();
  }

  // Changing the shipment adjusts the fields in place, so focus stays on the list.
  private updateProduct(): void {
    const product = this.products.find((item) => item.code === this.draft.product);
    if (!product) return;
    const window = this.stage.querySelector<HTMLElement>("[data-project]");
    if (window) window.hidden = !product.project;
    const units = this.stage.querySelector<HTMLInputElement>("#eq-units");
    if (units) units.max = String(product.max_units);
    const label = this.stage.querySelector<HTMLElement>('label[for="eq-units"]');
    if (label) label.textContent = `Number of ${product.unit.toLowerCase()}s`;
    const hint = this.stage.querySelector<HTMLElement>("#eq-units-hint");
    if (hint) hint.textContent = `Up to ${product.max_units}.`;
  }

  private async submit(form: string): Promise<void> {
    if (this.busy) return;
    this.errors = {};
    this.alert = "";
    if (form === "door") return this.go(this.draft.door);
    if (form === "customer") return this.startCustomer();
    if (form === "guest") return this.startGuest();
    if (form === "verify") return this.confirm();
    if (form === "request") return this.request();
    if (form === "accept") return this.acceptQuote();
  }

  private async act(action: string): Promise<void> {
    if (this.busy) return;
    this.errors = {};
    this.alert = "";
    if (action === "back") return this.go(this.step === "verify" ? this.draft.door : "door");
    if (action === "resend") return this.draft.door === "customer" ? this.startCustomer() : this.startGuest();
    if (action === "again") {
      this.quote = null;
      this.accepted = null;
      return this.go("request");
    }
    if (action === "alternative" && this.quote?.alternative) {
      this.draft.product = this.quote.alternative.product;
      this.quote = null;
      return this.request();
    }
    if (action === "reoffer") return this.request(true);
    if (action === "pdf") return this.download();
    if (action === "signout") {
      await this.client.logout().catch(() => undefined);
      this.client.token = null;
      this.session = null;
      this.quote = null;
      this.draft = { ...EMPTY, email: this.draft.email };
      return this.go("door");
    }
  }

  // ---- steps ---------------------------------------------------------------------

  private async startCustomer(): Promise<void> {
    const code = this.draft.customerCode.trim().toUpperCase();
    if (!/^[A-Z0-9][A-Z0-9-]{3,31}$/.test(code)) this.errors.customerCode = "Enter the customer code from your Kinward Freight documents.";
    if (!EMAIL.test(this.draft.email.trim())) this.errors.email = "Enter your work email, for example name@company.com.";
    if (this.invalid()) return;
    await this.run("Sending your code", async () => {
      const answer = await this.client.accessCustomer({ customer_code: code, email: this.draft.email.trim() });
      this.challenge = answer.challenge_id;
      this.draft.code = "";
      this.go("verify");
    });
  }

  private async startGuest(): Promise<void> {
    if (!this.draft.name.trim()) this.errors.name = "Enter your name.";
    if (!this.draft.company.trim()) this.errors.company = "Enter your company.";
    if (!EMAIL.test(this.draft.email.trim())) this.errors.email = "Enter your work email, for example name@company.com.";
    if (!this.draft.consent) this.errors.consent = "Please agree so that Kinward Freight can answer your request.";
    if (this.invalid()) return;
    await this.run("Sending your code", async () => {
      const answer = await this.client.accessGuest({
        email: this.draft.email.trim(), name: this.draft.name.trim(), company: this.draft.company.trim(),
        consent: true, website: this.draft.website,
      });
      this.challenge = answer.challenge_id;
      this.draft.code = "";
      this.go("verify");
    });
  }

  private async confirm(): Promise<void> {
    const code = this.draft.code.replace(/\s/g, "");
    if (!/^\d{6}$/.test(code)) this.errors.code = "Enter the six digits from the email.";
    if (this.invalid() || !this.challenge) return;
    await this.run("Checking your code", async () => {
      this.session = await this.client.verify(this.challenge as string, code);
      this.client.token = this.session.token;
      await this.loadCatalog();
      this.go("request");
    });
  }

  private async request(reoffer = false): Promise<void> {
    const product = this.products.find((item) => item.code === this.draft.product);
    const tomorrow = this.tomorrow();
    const units = Number(this.draft.units);
    if (!product) this.errors.product = "Choose a shipment.";
    if (!/^\d{4}-\d{2}-\d{2}$/.test(this.draft.pickup) || this.draft.pickup < tomorrow) {
      this.errors.pickup = `Choose a pickup date from ${day(tomorrow)}.`;
    }
    if (product && (!Number.isInteger(units) || units < 1 || units > product.max_units)) {
      this.errors.units = `Enter a number from 1 to ${product.max_units}.`;
    }
    if (product?.project && this.draft.serviceEnd && this.draft.serviceEnd < this.draft.pickup) {
      this.errors.serviceEnd = "The service end cannot be before the pickup date.";
    }
    if (this.invalid()) {
      if (this.step !== "request") this.go("request");
      return;
    }
    const body: QuoteIn = {
      product: this.draft.product, pickup: this.draft.pickup, units,
      service_end: product?.project && this.draft.serviceEnd ? this.draft.serviceEnd : null,
    };
    const previous = reoffer ? this.quote : null;
    const action = previous ? `reoffer:${previous.reference}` : `quote:${JSON.stringify(body)}`;
    await this.run("Calculating and archiving your quote", async () => {
      const key = this.key(action);
      this.quote = previous ? await this.client.reoffer(previous.reference, body, key) : await this.client.quote(body, key);
      this.keys.delete(action);
      this.accepted = null;
      this.go("result");
      this.watch();
    });
  }

  private async acceptQuote(): Promise<void> {
    const quote = this.quote;
    if (!quote) return;
    const order = this.draft.purchaseOrder.trim();
    if (order && !/^[A-Za-z0-9][A-Za-z0-9 ./_-]{0,63}$/.test(order)) {
      this.errors.purchaseOrder = "Use letters, digits, spaces and . / _ - only.";
    }
    if (this.invalid()) return;
    const action = `accept:${quote.reference}`;
    await this.run(quote.door === "guest" ? "Sending your request" : "Booking", async () => {
      this.accepted = await this.client.accept(quote.reference, order || null, this.key(action));
      this.keys.delete(action);
      this.go("accepted");
    });
  }

  private async download(): Promise<void> {
    const quote = this.quote;
    if (!quote?.document_url) return;
    await this.run("Preparing the PDF", async () => {
      const blob = await this.client.document(quote.reference);
      const link = document.createElement("a");
      link.href = URL.createObjectURL(blob);
      link.download = `Quote_${quote.reference}.pdf`;
      this.shadow.append(link);
      link.click();
      link.remove();
      window.setTimeout(() => URL.revokeObjectURL(link.href), 30_000);
      this.say("The PDF is downloading.");
    });
  }

  private watch(): void {
    window.clearTimeout(this.timer);
    if (this.quote?.state !== "PROCESSING") {
      this.polls = 0;
      return;
    }
    if (this.polls++ > 60) return;
    this.timer = window.setTimeout(async () => {
      if (!this.quote) return;
      try {
        const latest = await this.client.view(this.quote.reference);
        if (latest.state !== this.quote.state) {
          this.quote = latest;
          this.go("result");
        }
      } catch {
        // Keep waiting; the next poll tries again.
      }
      this.watch();
    }, 1000);
  }

  // ---- helpers -------------------------------------------------------------------

  private async run(working: string, task: () => Promise<void>): Promise<void> {
    this.busy = true;
    this.say(`${working}…`);
    this.mark(true);
    try {
      await task();
    } catch (error) {
      const problem = error instanceof ApiError ? error : new ApiError(0, "NETWORK", String(error));
      if (problem.code === "SESSION_REQUIRED") {
        this.session = null;
        this.client.token = null;
        this.step = "door";
      }
      this.alert = MESSAGES[problem.code] ?? problem.message;
      if (!(error instanceof ApiError)) console.error(error);
      try {
        this.render(false);
      } catch (failure) {
        console.error(failure);
        this.step = "door";
        this.render(false);
      }
      this.focusAlert();
    } finally {
      this.busy = false;
      this.mark(false);
    }
  }

  private mark(busy: boolean): void {
    this.stage.querySelector("form")?.setAttribute("aria-busy", String(busy));
    this.stage.querySelectorAll("button.primary").forEach((button) => button.setAttribute("aria-busy", String(busy)));
  }

  private key(action: string): string {
    if (!this.keys.has(action)) this.keys.set(action, newKey());
    return this.keys.get(action) as string;
  }

  private invalid(): boolean {
    const names = Object.keys(this.errors);
    if (!names.length) return false;
    this.alert = names.length === 1 ? "Please correct the field marked below." : `Please correct the ${names.length} fields marked below.`;
    this.render(false);
    const first = this.stage.querySelector<HTMLElement>('[aria-invalid="true"]');
    (first ?? this.stage.querySelector<HTMLElement>(".alert"))?.focus();
    return true;
  }

  private focusAlert(): void {
    this.stage.querySelector<HTMLElement>(".alert")?.focus();
  }

  private async loadCatalog(): Promise<void> {
    if (!this.products.length) [this.context, this.products] = await Promise.all([this.client.context(), this.client.products()]);
    if (!this.draft.product && this.products.length) this.draft.product = this.products[0].code;
    if (!this.draft.pickup) this.draft.pickup = addDays(this.today(), 16);
  }

  private today(): string {
    return this.context?.today ?? new Date().toISOString().slice(0, 10);
  }

  private tomorrow(): string {
    return addDays(this.today(), 1);
  }

  private go(step: Step): void {
    this.step = step;
    this.render(true);
  }

  private say(text: string): void {
    this.live.textContent = "";
    window.setTimeout(() => (this.live.textContent = text), 40);
  }

  private render(focus: boolean): void {
    const view = {
      door: () => this.doorView(), customer: () => this.customerView(), guest: () => this.guestView(),
      verify: () => this.verifyView(), request: () => this.requestView(), result: () => this.resultView(),
      accepted: () => this.acceptedView(),
    }[this.step]();
    this.stage.innerHTML = view.value;
    if (focus) {
      const heading = this.stage.querySelector<HTMLElement>("h2");
      heading?.focus();
      if (heading) this.say(heading.textContent ?? "");
    }
  }

  private alertBox(): Html {
    return this.alert ? html`<div class="alert" role="alert" tabindex="-1">${this.alert}</div>` : html``;
  }

  private field(name: keyof Draft, label: string, attributes: string, hint = ""): Html {
    const id = `eq-${name}`;
    const error = this.errors[name];
    const described = [hint && `${id}-hint`, error && `${id}-error`].filter(Boolean).join(" ");
    return html`<div class="field${error ? " invalid" : ""}">
      <label for="${id}">${label}</label>
      ${hint ? html`<p class="hint" id="${id}-hint">${hint}</p>` : ""}
      ${error ? html`<p class="error" id="${id}-error">${error}</p>` : ""}
      <input id="${id}" name="${name}" value="${String(this.draft[name])}" ${raw(attributes)}
        ${described ? html`aria-describedby="${described}"` : ""} ${error ? raw('aria-invalid="true"') : ""}>
    </div>`;
  }

  private progress(index: number, label: string): Html {
    return html`<p class="eyebrow">Step ${index} of 4 · ${label}</p>`;
  }

  // ---- views ---------------------------------------------------------------------

  private doorView(): Html {
    const choice = (door: Door, label: string, hint: string) => html`<div class="choice">
      <input type="radio" id="eq-door-${door}" name="door" value="${door}" ${this.draft.door === door ? raw("checked") : ""}
        aria-describedby="eq-door-${door}-hint">
      <label for="eq-door-${door}">${label}</label>
      <p class="hint" id="eq-door-${door}-hint">${hint}</p>
    </div>`;
    return html`<form data-form="door" novalidate>
      ${this.progress(1, "Start")}
      <h2 tabindex="-1">Get a quote in seconds</h2>
      <p class="lead">A firm price where approved rates cover your whole shipment. Otherwise a budget range or a clear reason.</p>
      ${this.alertBox()}
      <fieldset>
        <legend>How would you like to continue?</legend>
        ${choice("customer", "I have a customer code", "Your contract rates apply. We send a one-time code to an address on your account.")}
        ${choice("guest", "Continue as a guest", "You get the standard tariff. To book, Kinward Freight first opens a customer account for you.")}
      </fieldset>
      <div class="actions"><button type="submit" class="primary">Continue</button></div>
    </form>`;
  }

  private customerView(): Html {
    return html`<form data-form="customer" novalidate>
      ${this.progress(2, "Customer code")}
      <h2 tabindex="-1">Confirm your account</h2>
      <p class="lead">Enter your customer code and your work email. If the address belongs to your account, we send you a six-digit code.</p>
      ${this.alertBox()}
      ${this.field("customerCode", "Customer code", 'type="text" autocomplete="off" autocapitalize="characters" spellcheck="false" maxlength="32"', "As printed on your Kinward Freight invoices and documents.")}
      ${this.field("email", "Work email", 'type="email" autocomplete="email" maxlength="254"')}
      <div class="actions">
        <button type="submit" class="primary">Send code</button>
        <button type="button" data-action="back">Back</button>
      </div>
    </form>`;
  }

  private guestView(): Html {
    const error = this.errors.consent;
    return html`<form data-form="guest" novalidate>
      ${this.progress(2, "Guest")}
      <h2 tabindex="-1">Tell us who is asking</h2>
      <p class="lead">We confirm your email address with a six-digit code. You get the standard tariff.</p>
      ${this.alertBox()}
      ${this.field("name", "Your name", 'type="text" autocomplete="name" maxlength="100"')}
      ${this.field("company", "Company", 'type="text" autocomplete="organization" maxlength="120"')}
      ${this.field("email", "Work email", 'type="email" autocomplete="email" maxlength="254"')}
      <div class="check${error ? " invalid" : ""}">
        <input type="checkbox" id="eq-consent" name="consent" ${this.draft.consent ? raw("checked") : ""}
          ${error ? raw('aria-invalid="true" aria-describedby="eq-consent-error"') : ""}>
        <div>
          <label for="eq-consent">Kinward Freight may use these details to answer this request and to contact me about it.</label>
          ${error ? html`<p class="error" id="eq-consent-error">${error}</p>` : ""}
        </div>
      </div>
      <div class="trap" aria-hidden="true">
        <label for="eq-website">Leave this field empty</label>
        <input type="text" id="eq-website" name="website" tabindex="-1" autocomplete="off" value="${this.draft.website}">
      </div>
      <div class="actions">
        <button type="submit" class="primary">Send code</button>
        <button type="button" data-action="back">Back</button>
      </div>
    </form>`;
  }

  private verifyView(): Html {
    return html`<form data-form="verify" novalidate>
      ${this.progress(3, "Confirm")}
      <h2 tabindex="-1">Enter your code</h2>
      <p class="lead">${this.draft.door === "customer"
        ? "If the address belongs to the account, the code is on its way to"
        : "We sent a six-digit code to"} <strong>${this.draft.email.trim()}</strong>. It works once and expires in 10 minutes.</p>
      ${this.alertBox()}
      ${this.field("code", "Six-digit code", 'type="text" class="code" inputmode="numeric" autocomplete="one-time-code" maxlength="6"')}
      <div class="actions">
        <button type="submit" class="primary">Confirm</button>
        <button type="button" data-action="back">Use another address</button>
      </div>
      <button type="button" class="link" data-action="resend">Send a new code</button>
    </form>`;
  }

  private requestView(): Html {
    const product = this.products.find((item) => item.code === this.draft.product);
    const unit = (product?.unit ?? "Unit").toLowerCase();
    const tomorrow = this.tomorrow();
    const productError = this.errors.product;
    return html`<form data-form="request" novalidate>
      ${this.progress(4, this.session?.label ?? "Shipment")}
      <h2 tabindex="-1">Your shipment</h2>
      <p class="lead">${this.session?.door === "guest"
        ? "Guest request: prices use Kinward Freight's standard tariff."
        : "Your contract rates apply where your account has them."}</p>
      ${this.alertBox()}
      <div class="field${productError ? " invalid" : ""}">
        <label for="eq-product">Shipment</label>
        ${productError ? html`<p class="error" id="eq-product-error">${productError}</p>` : ""}
        <select id="eq-product" name="product" ${productError ? raw('aria-invalid="true" aria-describedby="eq-product-error"') : ""}>
          ${this.products.map((item) => html`<option value="${item.code}" ${item.code === this.draft.product ? raw("selected") : ""}>${item.name} · ${item.scope}</option>`)}
        </select>
      </div>
      ${this.field("pickup", "Pickup date", `type="date" min="${tomorrow}"`, `Earliest pickup: ${day(tomorrow)}.`)}
      <div data-project ${product?.project ? "" : raw("hidden")}>
        ${this.field("serviceEnd", "End of the delivery window (optional)", `type="date" min="${tomorrow}"`, "For project cargo only. Leave empty for a single day.")}
      </div>
      ${this.field("units", `Number of ${unit}s`, `type="number" inputmode="numeric" min="1" max="${product?.max_units ?? 1}" step="1"`, `Up to ${product?.max_units ?? 1}.`)}
      <div class="actions">
        <button type="submit" class="primary">Get my quote</button>
        <button type="button" data-action="signout">Sign out</button>
      </div>
      ${this.context ? html`<p class="note">${this.context.note}</p>` : ""}
    </form>`;
  }

  private resultView(): Html {
    const quote = this.quote as QuoteOut;
    const request = quote.request;
    const product = this.products.find((item) => item.code === request?.product);
    const count = request ? `${request.units} ${product?.unit.toLowerCase() ?? "unit"}${request.units === 1 ? "" : "s"}` : "";
    const what = request && product
      ? `${count}, ${product.name}, ${product.scope}. Pickup ${day(request.pickup)}.`
      : "";
    const reference = html`<div><dt>Reference</dt><dd class="mono">${quote.reference}${quote.version ? ` · edition ${quote.version}` : ""}</dd></div>`;
    const again = html`<button type="button" data-action="again">New quote</button>`;
    if (quote.state === "PUBLISHED" && quote.terms) {
      const terms = quote.terms;
      const sent = {
        queued: html`The PDF is on its way to <strong>${this.draft.email.trim()}</strong>.`,
        sent: html`We sent the PDF to <strong>${this.draft.email.trim()}</strong>.`,
        review: html`You can download the PDF here. A colleague checks the email delivery.`,
      }[quote.email ?? "queued"];
      if (terms.kind === "budget") {
        return html`<div>
          <p class="eyebrow">Budget range · not a bookable price</p>
          <h2 tabindex="-1" class="price">${money(terms.currency, terms.low)} to ${money(terms.currency, terms.high)}</h2>
          <p class="summary">${what}</p>
          <dl>
            ${reference}
            <div><dt>Data as of</dt><dd>${terms.data_as_of ? day(terms.data_as_of) : ""}</dd></div>
            <div><dt>Included</dt><dd>${terms.included_scope ?? ""}</dd></div>
            <div><dt>Not included</dt><dd>${terms.exclusions ?? ""}</dd></div>
          </dl>
          <p class="status">Archived and read back before you saw it. ${sent} Kinward Freight confirms a firm price after review.</p>
          <div class="actions"><button type="button" class="primary" data-action="pdf">Download PDF</button>${again}</div>
        </div>`;
      }
      const guest = quote.door === "guest";
      const field = this.errors.purchaseOrder;
      return html`<div>
        <p class="eyebrow">Firm quote${guest ? " · standard tariff" : ""}</p>
        <h2 tabindex="-1" class="price">${money(terms.currency, terms.amount)}</h2>
        <p class="summary">${what}</p>
        <dl>
          ${reference}
          <div><dt>Accept by</dt><dd>${terms.accept_by ? moment(terms.accept_by) : ""}</dd></div>
        </dl>
        <p class="status">Archived in the system of record and read back before you saw this price. ${sent}</p>
        ${this.alertBox()}
        <form class="book" data-form="accept" novalidate>
          <h3>${guest ? "Book this quote" : "Accept and book"}</h3>
          ${guest
            ? html`<p class="hint">To book, Kinward Freight first opens a customer account for you. We pass your request to our sales team.</p>`
            : html`<div class="field${field ? " invalid" : ""}">
                <label for="eq-purchaseOrder">Your purchase order (optional)</label>
                ${field ? html`<p class="error" id="eq-purchaseOrder-error">${field}</p>` : ""}
                <input type="text" id="eq-purchaseOrder" name="purchaseOrder" maxlength="64" value="${this.draft.purchaseOrder}"
                  ${field ? raw('aria-invalid="true" aria-describedby="eq-purchaseOrder-error"') : ""}>
              </div>`}
          <div class="actions">
            <button type="submit" class="primary">${guest ? "Request booking" : "Accept and book"}</button>
            <button type="button" data-action="pdf">Download PDF</button>
            ${again}
          </div>
        </form>
      </div>`;
    }
    if (quote.state === "UNAVAILABLE") {
      const alternative = quote.alternative;
      return html`<div>
        <p class="eyebrow">No online price for this scope</p>
        <h2 tabindex="-1">We cannot price this shipment online yet</h2>
        <p class="summary">${what}</p>
        <p class="status neutral">${quote.summary ?? ""}</p>
        <dl>${reference}</dl>
        ${this.alertBox()}
        <div class="actions">
          ${alternative ? html`<button type="button" class="primary" data-action="alternative">Get a quote for ${alternative.scope ?? alternative.product}</button>` : ""}
          ${again}
        </div>
      </div>`;
    }
    if (quote.state === "PROCESSING") {
      return html`<div aria-busy="true">
        <p class="eyebrow">Almost there</p>
        <h2 tabindex="-1">We are confirming the archive</h2>
        <p class="summary">Your price appears as soon as the system of record confirms the quote. This usually takes seconds.</p>
        <dl>${reference}</dl>
      </div>`;
    }
    if (quote.state === "EXPIRED_REQUOTE") {
      return html`<div>
        <p class="eyebrow">Expired</p>
        <h2 tabindex="-1">This quote can no longer be accepted</h2>
        <p class="summary">Request a new edition. It keeps the same quote family, so your history stays together.</p>
        <dl>${reference}</dl>
        ${this.alertBox()}
        <div class="actions"><button type="button" class="primary" data-action="reoffer">Request a new edition</button>${again}</div>
      </div>`;
    }
    return html`<div>
      <p class="eyebrow">In review</p>
      <h2 tabindex="-1">A colleague will check this quote</h2>
      <p class="summary">We could not complete it online. You do not need to do anything.</p>
      <dl>${reference}</dl>
      <div class="actions">${again}</div>
    </div>`;
  }

  private acceptedView(): Html {
    const result = this.accepted as AcceptOut;
    const again = html`<div class="actions"><button type="button" class="primary" data-action="again">New quote</button></div>`;
    if (result.status === "BOOKED") {
      return html`<div>
        <p class="eyebrow">Booked</p>
        <h2 tabindex="-1">Booking ${result.booking_number ?? ""} is confirmed</h2>
        <p class="summary">${result.message}</p>
        <dl>
          <div><dt>Quote</dt><dd class="mono">${this.quote?.reference ?? ""}</dd></div>
          <div><dt>Carrier space</dt><dd>${result.capacity === "CONFIRMED" ? "Confirmed" : "Confirmed in a separate step"}</dd></div>
        </dl>
        ${again}
      </div>`;
    }
    const titles: Record<string, string> = {
      ONBOARDING_REQUIRED: "Kinward Freight opens your customer account",
      PROCESSING: "Your booking is being confirmed",
      REQUOTE: "Please request a new quote",
      REVIEW_REQUIRED: "A colleague will check your booking",
    };
    return html`<div>
      <p class="eyebrow">Next step</p>
      <h2 tabindex="-1">${titles[result.status] ?? "Thank you"}</h2>
      <p class="summary">${result.message}</p>
      ${again}
    </div>`;
  }
}
