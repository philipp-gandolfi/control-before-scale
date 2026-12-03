/* Every Quote Has a Home · quote form web component 1.0 · prototype with synthetic data */
var p=class extends Error{constructor(t,e,r){super(r);this.status=t;this.code=e}},y=class{constructor(i,t){this.base=i;this.transport=t;this.token=null}async send(i,t,e,r){let s={Accept:"application/json"};e!==void 0&&(s["Content-Type"]="application/json"),this.token&&(s.Authorization=`Bearer ${this.token}`),r&&(s["Idempotency-Key"]=r);let n;try{n=await this.transport(this.base+t,{method:i,headers:s,body:e===void 0?void 0:JSON.stringify(e)})}catch{throw new p(0,"NETWORK","We could not reach the server.")}if(!n.ok){let d=`HTTP_${n.status}`,u=n.statusText;try{let c=await n.json();d=c.error??d,u=c.detail??u}catch{}throw new p(n.status,d,u)}return n}async json(i,t,e,r){let s=await this.send(i,t,e,r);return s.status===204?void 0:await s.json()}context(){return this.json("GET","/context")}products(){return this.json("GET","/products")}accessCustomer(i){return this.json("POST","/access/customer",i)}accessGuest(i){return this.json("POST","/access/guest",i)}verify(i,t){return this.json("POST","/access/verify",{challenge_id:i,code:t})}logout(){return this.json("POST","/access/logout")}quote(i,t){return this.json("POST","/quotes",i,t)}reoffer(i,t,e){return this.json("POST",`/quotes/${encodeURIComponent(i)}/reoffer`,t,e)}view(i){return this.json("GET",`/quotes/${encodeURIComponent(i)}`)}accept(i,t,e){return this.json("POST",`/quotes/${encodeURIComponent(i)}/accept`,{purchase_order:t},e)}async document(i){return(await this.send("GET",`/quotes/${encodeURIComponent(i)}/document`)).blob()}};var C={"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"},h=class{constructor(i){this.value=i}},l=a=>new h(a),$=a=>a instanceof h?a.value:Array.isArray(a)?a.map($).join(""):a===!1||a===null||a===void 0?"":String(a).replace(/[&<>"']/g,i=>C[i]);function o(a,...i){let t=a[0];return i.forEach((e,r)=>{t+=$(e)+a[r+1]}),new h(t)}function v(a,i){return i==null?"":new Intl.NumberFormat("en-US",{style:"currency",currency:a}).format(i/100)}var q=a=>a.split("-").map(Number);function m(a){let[i,t,e]=q(a);return new Intl.DateTimeFormat("en-US",{dateStyle:"medium",timeZone:"UTC"}).format(new Date(Date.UTC(i,t-1,e)))}function k(a){return new Intl.DateTimeFormat("en-US",{year:"numeric",month:"short",day:"numeric",hour:"numeric",minute:"2-digit",timeZoneName:"short"}).format(new Date(a))}function w(a,i){let[t,e,r]=q(a);return new Date(Date.UTC(t,e-1,r+i)).toISOString().slice(0,10)}function S(){let a=globalThis.crypto;if(typeof a.randomUUID=="function")return a.randomUUID();let i=a.getRandomValues(new Uint8Array(16));return Array.from(i,t=>t.toString(16).padStart(2,"0")).join("")}var E=`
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
`;var T={door:"customer",customerCode:"",email:"",name:"",company:"",consent:!1,website:"",code:"",product:"",pickup:"",serviceEnd:"",units:"1",purchaseOrder:""},I={NETWORK:"We could not reach Kinward Freight. Check your connection and try again.",RATE_LIMITED:"Too many attempts. Please wait a few minutes and try again.",ACCESS_DENIED:"That code did not work. Check the email or request a new code.",SESSION_REQUIRED:"Your session has ended. Please confirm your email address again.",NOT_FOUND:"We could not find this quote."},O=/^[^@\s]{1,64}@[^@\s]+\.[^@\s]+$/,b=class extends HTMLElement{constructor(){super();this.transport=(t,e)=>fetch(t,e);this.step="door";this.draft={...T};this.errors={};this.alert="";this.busy=!1;this.challenge=null;this.session=null;this.context=null;this.products=[];this.quote=null;this.accepted=null;this.keys=new Map;this.polls=0;this.shadow=this.attachShadow({mode:"open"})}connectedCallback(){if(this.stage)return;let t=new CSSStyleSheet;t.replaceSync(E),this.shadow.adoptedStyleSheets=[t],this.shadow.innerHTML='<p class="sr-only" role="status" aria-live="polite"></p><div class="panel"></div>',this.live=this.shadow.querySelector('[role="status"]'),this.stage=this.shadow.querySelector(".panel"),this.client=new y(this.getAttribute("api-base")??"/api/v1",(r,s)=>this.transport(r,s)),this.shadow.addEventListener("submit",r=>{r.preventDefault(),this.submit(r.target.dataset.form??"")}),this.shadow.addEventListener("click",r=>{let s=r.target.closest("[data-action]");s&&this.act(s.dataset.action??"")});let e=r=>this.sync(r.target);this.shadow.addEventListener("input",e),this.shadow.addEventListener("change",e),this.render(!1)}disconnectedCallback(){window.clearTimeout(this.timer)}sync(t){let e=t.name;e in this.draft&&(e==="consent"?this.draft.consent=t.checked:this.draft[e]=t.value,e==="product"&&this.updateProduct())}updateProduct(){let t=this.products.find(d=>d.code===this.draft.product);if(!t)return;let e=this.stage.querySelector("[data-project]");e&&(e.hidden=!t.project);let r=this.stage.querySelector("#eq-units");r&&(r.max=String(t.max_units));let s=this.stage.querySelector('label[for="eq-units"]');s&&(s.textContent=`Number of ${t.unit.toLowerCase()}s`);let n=this.stage.querySelector("#eq-units-hint");n&&(n.textContent=`Up to ${t.max_units}.`)}async submit(t){if(!this.busy){if(this.errors={},this.alert="",t==="door")return this.go(this.draft.door);if(t==="customer")return this.startCustomer();if(t==="guest")return this.startGuest();if(t==="verify")return this.confirm();if(t==="request")return this.request();if(t==="accept")return this.acceptQuote()}}async act(t){if(!this.busy){if(this.errors={},this.alert="",t==="back")return this.go(this.step==="verify"?this.draft.door:"door");if(t==="resend")return this.draft.door==="customer"?this.startCustomer():this.startGuest();if(t==="again")return this.quote=null,this.accepted=null,this.go("request");if(t==="alternative"&&this.quote?.alternative)return this.draft.product=this.quote.alternative.product,this.quote=null,this.request();if(t==="reoffer")return this.request(!0);if(t==="pdf")return this.download();if(t==="signout")return await this.client.logout().catch(()=>{}),this.client.token=null,this.session=null,this.quote=null,this.draft={...T,email:this.draft.email},this.go("door")}}async startCustomer(){let t=this.draft.customerCode.trim().toUpperCase();/^[A-Z0-9][A-Z0-9-]{3,31}$/.test(t)||(this.errors.customerCode="Enter the customer code from your Kinward Freight documents."),O.test(this.draft.email.trim())||(this.errors.email="Enter your work email, for example name@company.com."),!this.invalid()&&await this.run("Sending your code",async()=>{let e=await this.client.accessCustomer({customer_code:t,email:this.draft.email.trim()});this.challenge=e.challenge_id,this.draft.code="",this.go("verify")})}async startGuest(){this.draft.name.trim()||(this.errors.name="Enter your name."),this.draft.company.trim()||(this.errors.company="Enter your company."),O.test(this.draft.email.trim())||(this.errors.email="Enter your work email, for example name@company.com."),this.draft.consent||(this.errors.consent="Please agree so that Kinward Freight can answer your request."),!this.invalid()&&await this.run("Sending your code",async()=>{let t=await this.client.accessGuest({email:this.draft.email.trim(),name:this.draft.name.trim(),company:this.draft.company.trim(),consent:!0,website:this.draft.website});this.challenge=t.challenge_id,this.draft.code="",this.go("verify")})}async confirm(){let t=this.draft.code.replace(/\s/g,"");/^\d{6}$/.test(t)||(this.errors.code="Enter the six digits from the email."),!(this.invalid()||!this.challenge)&&await this.run("Checking your code",async()=>{this.session=await this.client.verify(this.challenge,t),this.client.token=this.session.token,await this.loadCatalog(),this.go("request")})}async request(t=!1){let e=this.products.find(c=>c.code===this.draft.product),r=this.tomorrow(),s=Number(this.draft.units);if(e||(this.errors.product="Choose a shipment."),(!/^\d{4}-\d{2}-\d{2}$/.test(this.draft.pickup)||this.draft.pickup<r)&&(this.errors.pickup=`Choose a pickup date from ${m(r)}.`),e&&(!Number.isInteger(s)||s<1||s>e.max_units)&&(this.errors.units=`Enter a number from 1 to ${e.max_units}.`),e?.project&&this.draft.serviceEnd&&this.draft.serviceEnd<this.draft.pickup&&(this.errors.serviceEnd="The service end cannot be before the pickup date."),this.invalid()){this.step!=="request"&&this.go("request");return}let n={product:this.draft.product,pickup:this.draft.pickup,units:s,service_end:e?.project&&this.draft.serviceEnd?this.draft.serviceEnd:null},d=t?this.quote:null,u=d?`reoffer:${d.reference}`:`quote:${JSON.stringify(n)}`;await this.run("Calculating and archiving your quote",async()=>{let c=this.key(u);this.quote=d?await this.client.reoffer(d.reference,n,c):await this.client.quote(n,c),this.keys.delete(u),this.accepted=null,this.go("result"),this.watch()})}async acceptQuote(){let t=this.quote;if(!t)return;let e=this.draft.purchaseOrder.trim();if(e&&!/^[A-Za-z0-9][A-Za-z0-9 ./_-]{0,63}$/.test(e)&&(this.errors.purchaseOrder="Use letters, digits, spaces and . / _ - only."),this.invalid())return;let r=`accept:${t.reference}`;await this.run(t.door==="guest"?"Sending your request":"Booking",async()=>{this.accepted=await this.client.accept(t.reference,e||null,this.key(r)),this.keys.delete(r),this.go("accepted")})}async download(){let t=this.quote;t?.document_url&&await this.run("Preparing the PDF",async()=>{let e=await this.client.document(t.reference),r=document.createElement("a");r.href=URL.createObjectURL(e),r.download=`Quote_${t.reference}.pdf`,this.shadow.append(r),r.click(),r.remove(),window.setTimeout(()=>URL.revokeObjectURL(r.href),3e4),this.say("The PDF is downloading.")})}watch(){if(window.clearTimeout(this.timer),this.quote?.state!=="PROCESSING"){this.polls=0;return}this.polls++>60||(this.timer=window.setTimeout(async()=>{if(this.quote){try{let t=await this.client.view(this.quote.reference);t.state!==this.quote.state&&(this.quote=t,this.go("result"))}catch{}this.watch()}},1e3))}async run(t,e){this.busy=!0,this.say(`${t}\u2026`),this.mark(!0);try{await e()}catch(r){let s=r instanceof p?r:new p(0,"NETWORK",String(r));s.code==="SESSION_REQUIRED"&&(this.session=null,this.client.token=null,this.step="door"),this.alert=I[s.code]??s.message,r instanceof p||console.error(r);try{this.render(!1)}catch(n){console.error(n),this.step="door",this.render(!1)}this.focusAlert()}finally{this.busy=!1,this.mark(!1)}}mark(t){this.stage.querySelector("form")?.setAttribute("aria-busy",String(t)),this.stage.querySelectorAll("button.primary").forEach(e=>e.setAttribute("aria-busy",String(t)))}key(t){return this.keys.has(t)||this.keys.set(t,S()),this.keys.get(t)}invalid(){let t=Object.keys(this.errors);return t.length?(this.alert=t.length===1?"Please correct the field marked below.":`Please correct the ${t.length} fields marked below.`,this.render(!1),(this.stage.querySelector('[aria-invalid="true"]')??this.stage.querySelector(".alert"))?.focus(),!0):!1}focusAlert(){this.stage.querySelector(".alert")?.focus()}async loadCatalog(){this.products.length||([this.context,this.products]=await Promise.all([this.client.context(),this.client.products()])),!this.draft.product&&this.products.length&&(this.draft.product=this.products[0].code),this.draft.pickup||(this.draft.pickup=w(this.today(),16))}today(){return this.context?.today??new Date().toISOString().slice(0,10)}tomorrow(){return w(this.today(),1)}go(t){this.step=t,this.render(!0)}say(t){this.live.textContent="",window.setTimeout(()=>this.live.textContent=t,40)}render(t){let e={door:()=>this.doorView(),customer:()=>this.customerView(),guest:()=>this.guestView(),verify:()=>this.verifyView(),request:()=>this.requestView(),result:()=>this.resultView(),accepted:()=>this.acceptedView()}[this.step]();if(this.stage.innerHTML=e.value,t){let r=this.stage.querySelector("h2");r?.focus(),r&&this.say(r.textContent??"")}}alertBox(){return this.alert?o`<div class="alert" role="alert" tabindex="-1">${this.alert}</div>`:o``}field(t,e,r,s=""){let n=`eq-${t}`,d=this.errors[t],u=[s&&`${n}-hint`,d&&`${n}-error`].filter(Boolean).join(" ");return o`<div class="field${d?" invalid":""}">
      <label for="${n}">${e}</label>
      ${s?o`<p class="hint" id="${n}-hint">${s}</p>`:""}
      ${d?o`<p class="error" id="${n}-error">${d}</p>`:""}
      <input id="${n}" name="${t}" value="${String(this.draft[t])}" ${l(r)}
        ${u?o`aria-describedby="${u}"`:""} ${d?l('aria-invalid="true"'):""}>
    </div>`}progress(t,e){return o`<p class="eyebrow">Step ${t} of 4 · ${e}</p>`}doorView(){let t=(e,r,s)=>o`<div class="choice">
      <input type="radio" id="eq-door-${e}" name="door" value="${e}" ${this.draft.door===e?l("checked"):""}
        aria-describedby="eq-door-${e}-hint">
      <label for="eq-door-${e}">${r}</label>
      <p class="hint" id="eq-door-${e}-hint">${s}</p>
    </div>`;return o`<form data-form="door" novalidate>
      ${this.progress(1,"Start")}
      <h2 tabindex="-1">Get a quote in seconds</h2>
      <p class="lead">A firm price where approved rates cover your whole shipment. Otherwise a budget range or a clear reason.</p>
      ${this.alertBox()}
      <fieldset>
        <legend>How would you like to continue?</legend>
        ${t("customer","I have a customer code","Your contract rates apply. We send a one-time code to an address on your account.")}
        ${t("guest","Continue as a guest","You get the standard tariff. To book, Kinward Freight first opens a customer account for you.")}
      </fieldset>
      <div class="actions"><button type="submit" class="primary">Continue</button></div>
    </form>`}customerView(){return o`<form data-form="customer" novalidate>
      ${this.progress(2,"Customer code")}
      <h2 tabindex="-1">Confirm your account</h2>
      <p class="lead">Enter your customer code and your work email. If the address belongs to your account, we send you a six-digit code.</p>
      ${this.alertBox()}
      ${this.field("customerCode","Customer code",'type="text" autocomplete="off" autocapitalize="characters" spellcheck="false" maxlength="32"',"As printed on your Kinward Freight invoices and documents.")}
      ${this.field("email","Work email",'type="email" autocomplete="email" maxlength="254"')}
      <div class="actions">
        <button type="submit" class="primary">Send code</button>
        <button type="button" data-action="back">Back</button>
      </div>
    </form>`}guestView(){let t=this.errors.consent;return o`<form data-form="guest" novalidate>
      ${this.progress(2,"Guest")}
      <h2 tabindex="-1">Tell us who is asking</h2>
      <p class="lead">We confirm your email address with a six-digit code. You get the standard tariff.</p>
      ${this.alertBox()}
      ${this.field("name","Your name",'type="text" autocomplete="name" maxlength="100"')}
      ${this.field("company","Company",'type="text" autocomplete="organization" maxlength="120"')}
      ${this.field("email","Work email",'type="email" autocomplete="email" maxlength="254"')}
      <div class="check${t?" invalid":""}">
        <input type="checkbox" id="eq-consent" name="consent" ${this.draft.consent?l("checked"):""}
          ${t?l('aria-invalid="true" aria-describedby="eq-consent-error"'):""}>
        <div>
          <label for="eq-consent">Kinward Freight may use these details to answer this request and to contact me about it.</label>
          ${t?o`<p class="error" id="eq-consent-error">${t}</p>`:""}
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
    </form>`}verifyView(){return o`<form data-form="verify" novalidate>
      ${this.progress(3,"Confirm")}
      <h2 tabindex="-1">Enter your code</h2>
      <p class="lead">${this.draft.door==="customer"?"If the address belongs to the account, the code is on its way to":"We sent a six-digit code to"} <strong>${this.draft.email.trim()}</strong>. It works once and expires in 10 minutes.</p>
      ${this.alertBox()}
      ${this.field("code","Six-digit code",'type="text" class="code" inputmode="numeric" autocomplete="one-time-code" maxlength="6"')}
      <div class="actions">
        <button type="submit" class="primary">Confirm</button>
        <button type="button" data-action="back">Use another address</button>
      </div>
      <button type="button" class="link" data-action="resend">Send a new code</button>
    </form>`}requestView(){let t=this.products.find(n=>n.code===this.draft.product),e=(t?.unit??"Unit").toLowerCase(),r=this.tomorrow(),s=this.errors.product;return o`<form data-form="request" novalidate>
      ${this.progress(4,this.session?.label??"Shipment")}
      <h2 tabindex="-1">Your shipment</h2>
      <p class="lead">${this.session?.door==="guest"?"Guest request: prices use Kinward Freight's standard tariff.":"Your contract rates apply where your account has them."}</p>
      ${this.alertBox()}
      <div class="field${s?" invalid":""}">
        <label for="eq-product">Shipment</label>
        ${s?o`<p class="error" id="eq-product-error">${s}</p>`:""}
        <select id="eq-product" name="product" ${s?l('aria-invalid="true" aria-describedby="eq-product-error"'):""}>
          ${this.products.map(n=>o`<option value="${n.code}" ${n.code===this.draft.product?l("selected"):""}>${n.name} · ${n.scope}</option>`)}
        </select>
      </div>
      ${this.field("pickup","Pickup date",`type="date" min="${r}"`,`Earliest pickup: ${m(r)}.`)}
      <div data-project ${t?.project?"":l("hidden")}>
        ${this.field("serviceEnd","End of the delivery window (optional)",`type="date" min="${r}"`,"For project cargo only. Leave empty for a single day.")}
      </div>
      ${this.field("units",`Number of ${e}s`,`type="number" inputmode="numeric" min="1" max="${t?.max_units??1}" step="1"`,`Up to ${t?.max_units??1}.`)}
      <div class="actions">
        <button type="submit" class="primary">Get my quote</button>
        <button type="button" data-action="signout">Sign out</button>
      </div>
      ${this.context?o`<p class="note">${this.context.note}</p>`:""}
    </form>`}resultView(){let t=this.quote,e=t.request,r=this.products.find(c=>c.code===e?.product),s=e?`${e.units} ${r?.unit.toLowerCase()??"unit"}${e.units===1?"":"s"}`:"",n=e&&r?`${s}, ${r.name}, ${r.scope}. Pickup ${m(e.pickup)}.`:"",d=o`<div><dt>Reference</dt><dd class="mono">${t.reference}${t.version?` \xB7 edition ${t.version}`:""}</dd></div>`,u=o`<button type="button" data-action="again">New quote</button>`;if(t.state==="PUBLISHED"&&t.terms){let c=t.terms,x={queued:o`The PDF is on its way to <strong>${this.draft.email.trim()}</strong>.`,sent:o`We sent the PDF to <strong>${this.draft.email.trim()}</strong>.`,review:o`You can download the PDF here. A colleague checks the email delivery.`}[t.email??"queued"];if(c.kind==="budget")return o`<div>
          <p class="eyebrow">Budget range · not a bookable price</p>
          <h2 tabindex="-1" class="price">${v(c.currency,c.low)} to ${v(c.currency,c.high)}</h2>
          <p class="summary">${n}</p>
          <dl>
            ${d}
            <div><dt>Data as of</dt><dd>${c.data_as_of?m(c.data_as_of):""}</dd></div>
            <div><dt>Included</dt><dd>${c.included_scope??""}</dd></div>
            <div><dt>Not included</dt><dd>${c.exclusions??""}</dd></div>
          </dl>
          <p class="status">Archived and read back before you saw it. ${x} Kinward Freight confirms a firm price after review.</p>
          <div class="actions"><button type="button" class="primary" data-action="pdf">Download PDF</button>${u}</div>
        </div>`;let f=t.door==="guest",g=this.errors.purchaseOrder;return o`<div>
        <p class="eyebrow">Firm quote${f?" \xB7 standard tariff":""}</p>
        <h2 tabindex="-1" class="price">${v(c.currency,c.amount)}</h2>
        <p class="summary">${n}</p>
        <dl>
          ${d}
          <div><dt>Accept by</dt><dd>${c.accept_by?k(c.accept_by):""}</dd></div>
        </dl>
        <p class="status">Archived in the system of record and read back before you saw this price. ${x}</p>
        ${this.alertBox()}
        <form class="book" data-form="accept" novalidate>
          <h3>${f?"Book this quote":"Accept and book"}</h3>
          ${f?o`<p class="hint">To book, Kinward Freight first opens a customer account for you. We pass your request to our sales team.</p>`:o`<div class="field${g?" invalid":""}">
                <label for="eq-purchaseOrder">Your purchase order (optional)</label>
                ${g?o`<p class="error" id="eq-purchaseOrder-error">${g}</p>`:""}
                <input type="text" id="eq-purchaseOrder" name="purchaseOrder" maxlength="64" value="${this.draft.purchaseOrder}"
                  ${g?l('aria-invalid="true" aria-describedby="eq-purchaseOrder-error"'):""}>
              </div>`}
          <div class="actions">
            <button type="submit" class="primary">${f?"Request booking":"Accept and book"}</button>
            <button type="button" data-action="pdf">Download PDF</button>
            ${u}
          </div>
        </form>
      </div>`}if(t.state==="UNAVAILABLE"){let c=t.alternative;return o`<div>
        <p class="eyebrow">No online price for this scope</p>
        <h2 tabindex="-1">We cannot price this shipment online yet</h2>
        <p class="summary">${n}</p>
        <p class="status neutral">${t.summary??""}</p>
        <dl>${d}</dl>
        ${this.alertBox()}
        <div class="actions">
          ${c?o`<button type="button" class="primary" data-action="alternative">Get a quote for ${c.scope??c.product}</button>`:""}
          ${u}
        </div>
      </div>`}return t.state==="PROCESSING"?o`<div aria-busy="true">
        <p class="eyebrow">Almost there</p>
        <h2 tabindex="-1">We are confirming the archive</h2>
        <p class="summary">Your price appears as soon as the system of record confirms the quote. This usually takes seconds.</p>
        <dl>${d}</dl>
      </div>`:t.state==="EXPIRED_REQUOTE"?o`<div>
        <p class="eyebrow">Expired</p>
        <h2 tabindex="-1">This quote can no longer be accepted</h2>
        <p class="summary">Request a new edition. It keeps the same quote family, so your history stays together.</p>
        <dl>${d}</dl>
        ${this.alertBox()}
        <div class="actions"><button type="button" class="primary" data-action="reoffer">Request a new edition</button>${u}</div>
      </div>`:o`<div>
      <p class="eyebrow">In review</p>
      <h2 tabindex="-1">A colleague will check this quote</h2>
      <p class="summary">We could not complete it online. You do not need to do anything.</p>
      <dl>${d}</dl>
      <div class="actions">${u}</div>
    </div>`}acceptedView(){let t=this.accepted,e=o`<div class="actions"><button type="button" class="primary" data-action="again">New quote</button></div>`;return t.status==="BOOKED"?o`<div>
        <p class="eyebrow">Booked</p>
        <h2 tabindex="-1">Booking ${t.booking_number??""} is confirmed</h2>
        <p class="summary">${t.message}</p>
        <dl>
          <div><dt>Quote</dt><dd class="mono">${this.quote?.reference??""}</dd></div>
          <div><dt>Carrier space</dt><dd>${t.capacity==="CONFIRMED"?"Confirmed":"Confirmed in a separate step"}</dd></div>
        </dl>
        ${e}
      </div>`:o`<div>
      <p class="eyebrow">Next step</p>
      <h2 tabindex="-1">${{ONBOARDING_REQUIRED:"Kinward Freight opens your customer account",PROCESSING:"Your booking is being confirmed",REQUOTE:"Please request a new quote",REVIEW_REQUIRED:"A colleague will check your booking"}[t.status]??"Thank you"}</h2>
      <p class="summary">${t.message}</p>
      ${e}
    </div>`}};customElements.get("eq-quote-form")||customElements.define("eq-quote-form",b);export{b as QuoteForm};
