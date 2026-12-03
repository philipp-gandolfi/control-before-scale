# Control Before Scale

[![tests](https://github.com/philipp-gandolfi/control-before-scale/actions/workflows/tests.yml/badge.svg)](https://github.com/philipp-gandolfi/control-before-scale/actions/workflows/tests.yml)

**How a board sets goals, decision rights and the terms for scaling an AI pilot: a 93-page board paper and the working code behind it.**

Gandolfi Insight Working Paper 2026/02 · Edition 1.0 · December 2026 · Philipp Gandolfi

[Read the paper (PDF)](01_Board/GandolfiInsight_ControlBeforeScale_WP2026-02_Ed1.0.pdf) · [Architecture](02_Architecture/ARCHITECTURE.txt) · [The nine modules](MODULES.txt) · [Test record](04_Verification/README.txt)

---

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

## What is verified, and what is not

**Verified.** On 2 December 2026, with Python 3.13.18, 2,951 test ids in 14 automated suites ran as recorded in [`04_Verification`](04_Verification/README.txt). Several suites add full branch coverage and mutation tests.

**Not yet shown.** Every record in the kit is invented and marked MODEL. No module has run in a company's live environment, and the interplay of the modules has not been tested: 13 of 18 interfaces are specified, none is tested on both sides. The paper says so in Chapter 8, and the [architecture page](02_Architecture/ARCHITECTURE.txt) names the three gaps that matter most.

## Run the tests

You need Python 3.13. The browser suite and the TypeScript check of M02 also need Node.js 20 or later.

```
python tools/run_all.py --setup          # builds the test environments in .venvs
python tools/run_all.py                  # all 14 automated suites
python tools/run_all.py --python-only    # without the two Node.js suites of M02
```

The runner works on a temporary copy of `03_Modules` and compares every collected test id with `04_Verification`. Exit code 0 means every suite matched and no test failed. [GitHub Actions](https://github.com/philipp-gandolfi/control-before-scale/actions/workflows/tests.yml) runs the 12 Python suites (2,946 test ids) on every push to `main`.

## How this was built

Philipp Gandolfi specified the modules and their acceptance tests from more than ten years in international freight forwarding. He built them with AI coding assistants (Claude, ChatGPT and Grok), had the models review each other's work in red-team rounds, and accepted each module only against its tests. The paper documents the method, the archive of works and every open point.

## License

The whole kit is published here for review. [`LICENSE.txt`](LICENSE.txt) sets the terms: apart from the conformance kit, use of the material requires a written agreement with Gandolfi Insight. The conformance kit `cw1kit` in `03_Modules/M09_Conformance_Kit/CW1_Engineering_Pack` (`pyproject.toml`, `src/` and the Python files in `tests/`) is open source under the Apache License 2.0.

## Fictional case and trademarks

Kinward, Inc. and Kinward Freight, Inc. are fictional. All people, companies, addresses, rates and shipments in the data are invented. CargoWise and eAdaptor are trademarks of WiseTech Global; Microsoft 365, Azure, Excel and Access are trademarks of Microsoft; Claude is a trademark of Anthropic. This project is not affiliated with or endorsed by any of them.

## Contact

Philipp Gandolfi · Gandolfi Insight · Pratteln, Switzerland
[philipp.gandolfi@gmail.com](mailto:philipp.gandolfi@gmail.com) · [LinkedIn](https://www.linkedin.com/in/grinderxxi)
