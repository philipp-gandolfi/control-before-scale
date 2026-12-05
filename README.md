# Control Before Scale

[![tests](https://github.com/philipp-gandolfi/control-before-scale/actions/workflows/tests.yml/badge.svg)](https://github.com/philipp-gandolfi/control-before-scale/actions/workflows/tests.yml)

**How a board sets goals, decision rights and the terms for scaling an AI pilot: a 93-page board paper and the working code behind it.**

Gandolfi Insight Working Paper 2026/02 · Edition 1.0 · December 2026 · Philipp Gandolfi

[Read the paper (PDF)](01_Board/GandolfiInsight_ControlBeforeScale_WP2026-02_Ed1.0.pdf) · [Architecture](02_Architecture/ARCHITECTURE.txt) · [The nine modules](MODULES.txt) · [Test record](04_Verification/README.txt)

**Research edition 2.0.** [Human Approvals as a Design Variable](https://doi.org/10.5281/zenodo.24870580) turns the paper's measurement rule into a design science method: every human approval a step requires caps automation, and the cap $A^*=1-\lambda/N$ can be computed before a target is signed. English and German, with proofs, on Zenodo. [Model code and figures](https://doi.org/10.5281/zenodo.24870582).

---

## Control Before Scale in 60 seconds

- **The problem.** A customer asks whether his order has been accepted. Someone finds the email in a shared inbox, and the answer still has to be looked up somewhere else.
- **The rule.** Every business object gets a home: one place where its facts count, one person who answers for it, one defined way to change it.
- **The ask.** One ocean import lane, 120 days, and a rule signed before launch that decides whether the pilot continues.
- **The honest limit.** Everything runs on model data. Nothing has run in a live company environment, and the integration between the modules is not yet verified.

**[Try the demo](https://github.com/philipp-gandolfi/freight-order-demo):** one order reference from quote to order to handoff, and a missing customs release that stops the handoff. Five minutes, no account.

## Start here: operations and process design

- [M05 Who Decides Next?](03_Modules/M05_Who_Decides_Next/MODULE.txt): operational ownership, decision rights and escalation
- [M04 Every Handoff Has a Home](03_Modules/M04_Every_Handoff_Has_a_Home/MODULE.txt): accountable handoffs and evidence requirements
- [M08 Control Tower](03_Modules/M08_Control_Tower/MODULE.txt): shipment visibility and operational reporting
- [M09 Conformance Kit](03_Modules/M09_Conformance_Kit/MODULE.txt): system requirements and verifiable acceptance criteria

These reference modules illustrate process design on model data, not production deployments.

## The idea

John Doe sells on a marketplace and writes to the forwarder to ask whether his order has been accepted. Someone finds his email in a shared inbox. To answer him, the team still has to look somewhere else for the fact.

The paper starts with one rule: **every business object gets a home.** One place where its facts count, one person who answers for it and one defined way to change it. An AI agent may read and draft. A rule signed in advance may carry out routine work. People decide the uncertain cases.

The paper turns that rule into five decisions a board can sign and a 120-day pilot on one ocean import lane, ended or continued by a rule agreed before launch. This repository holds the paper and the kit that puts the rule into code.

## What is in the kit

| Module | What it does | Built with | Test ids |
|---|---|---|---:|
| M01 Every Message Has a Home | Files each customer message to its shipment job, with a reply draft and the evidence | Python, Microsoft Graph, Azure (Bicep), SQL | 1,554 |
| M02 Every Quote Has a Home | Quote model and customer door: API, sign-in, form | Python (FastAPI), TypeScript | 163 |
| M03 Every Order Has a Home | One reference from the order to delivery and the released invoice | Python | 348 |
| M04 Every Handoff Has a Home | An owner, a deadline and evidence for each handoff | Python, SQL | 113 |
| M05 Who Decides Next? | Who decides, who covers, the limit and the evidence at every step that changes cost, risk or service | Python | 398 |
| M06 Proof of Delivery | Tracks each board decision like a shipment, up to its proof of delivery | Excel (31 sheets), optional VBA | by hand |
| M07 Every Number Has a Home | The CEO's monthly figures, from the export to the letter | Access/VBA, Power Query, Excel, Python check | 1 |
| M08 Control Tower | Build kit on Microsoft 365 with a setup tool that plans every change before it makes one | Python, HTML | 69 |
| M09 Conformance Kit | Eight requirements and 42 acceptance criteria for the core system, with a kit that tests it from the outside | Python, Gherkin, JSON Schema | 305 |

About 42,500 lines of code. The single test id of M07 compares all twelve KPIs over three model months between two independent computations. M06 is accepted by hand in desktop Excel; its host cases are in `04_Verification`.

```mermaid
flowchart TB
  S["5 · Steering<br/>M08 Control Tower · M07 Every Number Has a Home · M06 Proof of Delivery"]
  R["4 · Rules and flows<br/>M05 Who Decides Next? · M03 Order · M04 Handoff · M02 Quote · M01 Message"]
  D["3 · Data contract<br/>proposed in the paper, not built"]
  SOR["2 · System of record<br/>CargoWise One"]
  P["1 · Platform<br/>CargoWise One · Microsoft 365"]
  E["Edge · M09 Conformance Kit<br/>tests layer 2 from the outside"]
  S --> R --> D --> SOR --> P
  E -.-> SOR
```

## Verification status

- **Recorded automated suites:** 14 suites with 2,951 test ids, run on 2 December 2026 with Python 3.13.18 ([`04_Verification`](04_Verification/README.txt)). Several suites add full branch coverage and mutation tests.
- **GitHub CI:** 12 Python suites with 2,946 test ids on every push to `main`.
- **Cross-module integration:** not yet verified. 13 of 18 interfaces are specified; none is tested on both sides. The [architecture page](02_Architecture/ARCHITECTURE.txt) names the three gaps that matter most.
- **Freight Order Demo:** M03 and M04 run on one model order and must hold the same order key and quote edition ([freight-order-demo](https://github.com/philipp-gandolfi/freight-order-demo), seven integration tests).
- **Production deployment:** none.
- **Data:** fictional model records, each marked MODEL.
- **License:** published for review; only `cw1kit` is open source under Apache 2.0.

The paper states these limits in Chapter 8.

## Run the tests

[![Open in GitHub Codespaces](https://github.com/codespaces/badge.svg)](https://codespaces.new/philipp-gandolfi/control-before-scale?quickstart=1)

**No install:** open a codespace, wait until the terminal is ready (about two minutes), then run `python tools/run_all.py --python-only`. The test environments are built while the codespace starts. The 12 Python suites take a few minutes on the smallest machine. A codespace runs on the free monthly hours of your own GitHub account.

You need Python 3.13. The browser suite and the TypeScript check of M02 also need Node.js 20 or later.

```
python tools/run_all.py --setup          # builds the test environments in .venvs
python tools/run_all.py                  # all 14 automated suites
python tools/run_all.py --python-only    # without the two Node.js suites of M02
```

The runner works on a temporary copy of `03_Modules` and compares every collected test id with `04_Verification`. Exit code 0 means every suite matched and no test failed. [GitHub Actions](https://github.com/philipp-gandolfi/control-before-scale/actions/workflows/tests.yml) runs the 12 Python suites (2,946 test ids) on every push to `main` and on every pull request.

## How this was built

Philipp Gandolfi translated operational requirements from more than ten years in international freight forwarding into process specifications, decision rules and acceptance criteria. AI coding assistants (Claude, ChatGPT and Grok) implemented the reference modules, cross-model red-team reviews challenged their output, and each module was accepted against its tests. External validation and production readiness remain separate steps. The paper documents the method, the archive of works and every open point.

## License

The whole kit is published here for review. [`LICENSE.txt`](LICENSE.txt) sets the terms: anyone may run the kit locally to evaluate it (section 9); apart from that and the conformance kit, use of the material requires a written agreement with Gandolfi Insight. The conformance kit `cw1kit` in `03_Modules/M09_Conformance_Kit/CW1_Engineering_Pack` (`pyproject.toml`, `src/` and the Python files in `tests/`) is open source under the Apache License 2.0. From version 0.3.0 it continues as a standalone package: [cw1kit](https://github.com/philipp-gandolfi/cw1kit).

## Fictional case and trademarks

Kinward, Inc. and Kinward Freight, Inc. are fictional. All people, companies, addresses, rates and shipments in the data are invented. CargoWise and eAdaptor are trademarks of WiseTech Global; Microsoft 365, Azure, Excel and Access are trademarks of Microsoft; Claude is a trademark of Anthropic. This project is not affiliated with or endorsed by any of them.

## Contact

Philipp Gandolfi · Gandolfi Insight · Basel, Switzerland
[philipp.gandolfi@gmail.com](mailto:philipp.gandolfi@gmail.com) · [LinkedIn](https://www.linkedin.com/in/grinderxxi)
