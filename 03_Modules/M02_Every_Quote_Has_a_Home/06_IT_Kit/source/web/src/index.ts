import { QuoteForm } from "./eq-quote-form";

export { QuoteForm };
export type { Transport } from "./client";

if (!customElements.get("eq-quote-form")) customElements.define("eq-quote-form", QuoteForm);
