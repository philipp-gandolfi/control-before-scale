// Series palette as custom properties. A host page can override any of them.
export const STYLES = `
:host {
  --eq-navy: #183650;
  --eq-blue: #007DBA;
  --eq-sky: #75CEF5;
  --eq-ice: #DFEEFF;
  --eq-ink: #15222E;
  --eq-slate: #56677A;
  --eq-line: #D3DCE5;
  --eq-mist: #F2F6FA;
  --eq-error: #A4262C;
  display: block;
  color: var(--eq-ink);
  font-family: inherit;
  font-size: 16px;
  line-height: 1.5;
}
* { box-sizing: border-box; }
[hidden] { display: none !important; }
.panel { background: #fff; border: 1px solid var(--eq-line); border-radius: 6px; padding: 24px; max-width: 720px; }
.eyebrow { margin: 0 0 6px; color: var(--eq-blue); font-size: 12px; font-weight: 700; letter-spacing: .12em; text-transform: uppercase; }
h2 { margin: 0; color: var(--eq-navy); font: 700 22px/1.25 Poppins, Inter, system-ui, sans-serif; }
h2:focus { outline: none; }
h2:focus-visible { outline: 3px solid var(--eq-blue); outline-offset: 4px; }
.price { font-size: clamp(28px, 5vw, 38px); line-height: 1.12; overflow-wrap: anywhere; }
.lead, .summary { margin: 10px 0 0; color: var(--eq-slate); }
form { margin: 0; }
fieldset { margin: 18px 0 0; padding: 0; border: 0; }
legend { padding: 0; margin-bottom: 8px; font-weight: 600; }
.choice { display: grid; grid-template-columns: 24px 1fr; gap: 2px 10px; align-items: start; padding: 14px; margin-top: 8px; border: 1px solid var(--eq-line); border-radius: 6px; }
.choice:has(input:checked) { border-color: var(--eq-blue); background: var(--eq-ice); box-shadow: inset 3px 0 0 var(--eq-blue); }
.choice input { width: 20px; height: 20px; margin: 2px 0 0; accent-color: var(--eq-blue); }
.choice label { font-weight: 600; color: var(--eq-navy); cursor: pointer; }
.choice .hint { grid-column: 2; margin: 0; }
.field { margin-top: 18px; }
.field label { display: block; font-weight: 600; }
.hint { margin: 2px 0 0; color: var(--eq-slate); font-size: 14px; }
.error { margin: 4px 0 0; color: var(--eq-error); font-size: 14px; font-weight: 600; }
input[type="text"], input[type="email"], input[type="date"], input[type="number"], select {
  display: block; width: 100%; max-width: 420px; min-height: 44px; margin-top: 6px; padding: 9px 12px;
  border: 1px solid #7A8899; border-radius: 4px; background: #fff; color: var(--eq-ink); font: inherit;
}
input.code { max-width: 180px; letter-spacing: .3em; font-variant-numeric: tabular-nums; }
.invalid input, .invalid select { border: 2px solid var(--eq-error); }
.check { display: grid; grid-template-columns: 24px 1fr; gap: 10px; margin-top: 18px; align-items: start; }
.check input { width: 20px; height: 20px; margin: 2px 0 0; accent-color: var(--eq-blue); }
.trap { position: absolute; left: -10000px; width: 1px; height: 1px; overflow: hidden; }
.actions { display: flex; flex-wrap: wrap; gap: 10px; margin-top: 22px; }
button {
  min-height: 44px; padding: 10px 16px; border: 1px solid var(--eq-line); border-radius: 4px;
  background: #fff; color: var(--eq-navy); font-family: inherit; font-size: 15px; font-weight: 600;
  line-height: 1.3; cursor: pointer;
}
button.primary { background: var(--eq-navy); border-color: var(--eq-navy); color: #fff; }
button.primary:hover { background: #0F2438; }
button:not(.primary):hover { border-color: var(--eq-blue); }
button.link { min-height: 44px; padding: 10px 0; border: 0; background: none; color: var(--eq-blue); text-decoration: underline; text-underline-offset: 3px; }
button:focus-visible, input:focus-visible, select:focus-visible, .alert:focus-visible { outline: 3px solid var(--eq-blue); outline-offset: 2px; }
button[aria-busy="true"] { cursor: progress; }
.alert { margin-top: 16px; padding: 12px 14px; border-left: 4px solid var(--eq-error); background: #FDF3F4; font-weight: 600; }
.alert:focus { outline: none; }
.status { margin-top: 18px; padding: 11px 13px; border-left: 3px solid var(--eq-blue); background: var(--eq-ice); font-size: 15px; }
.status.neutral { border-left-color: var(--eq-navy); background: var(--eq-mist); }
dl { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px 18px; margin: 18px 0 0; }
dt { color: var(--eq-slate); font-size: 12px; font-weight: 600; letter-spacing: .06em; text-transform: uppercase; }
dd { margin: 2px 0 0; font-size: 15px; overflow-wrap: anywhere; }
dd.mono { font: 13px ui-monospace, SFMono-Regular, Consolas, monospace; }
.book { margin-top: 22px; padding-top: 18px; border-top: 1px solid var(--eq-line); }
.book h3 { margin: 0; color: var(--eq-navy); font-size: 17px; }
.sr-only { position: absolute; width: 1px; height: 1px; padding: 0; margin: -1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; border: 0; }
.note { margin-top: 18px; color: var(--eq-slate); font-size: 13px; }
@media (max-width: 600px) {
  .panel { padding: 18px; }
  dl { grid-template-columns: 1fr; }
  .actions button { flex: 1 1 100%; }
}
`;
