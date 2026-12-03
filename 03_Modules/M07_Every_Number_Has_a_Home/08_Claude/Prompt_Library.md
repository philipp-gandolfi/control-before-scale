# Monthly CEO Letter: Prompt Library

Beta edition · November 2026

Use these prompts in the company Claude project **Monthly CEO Letter**, with **Project_Instructions.md** installed as its instructions, on the approved Team or Enterprise plan. Export a released report, check its manifest and upload its nine CSV files. Keep one current Pack in the conversation; the trend file already carries the released history. When you draft from a correction report, start a new conversation.

Only the Pack is evidence for numbers. Decision questions, a draft to check and role-only excerpts from a signed letter are task context. Paste only the text a prompt needs. Never attach raw records, names, signatures, screenshots or workbooks.

The number rules, in short: quote the Display column wherever one exists and counts as they stand; write a change's sign as a word in a sentence if you like, never its digits differently; create no new number; keep a number from a decision question word for word and cite it as "Prompt (decision question)." A prompt produces a draft for review. It approves nothing and sends nothing.

## P-01 Monthly CEO letter

**Purpose.** Draft the monthly letter from the released totals: one clear observation and no more than three decisions.

**When.** After the CFO releases the report and the CEO's office has checked the exported Pack.

**Upload.** The nine files of the released report. Paste the CEO's decision questions into the prompt if there are any.

**Prompt to paste**

```text
Use the uploaded Claude Pack and your project instructions.

Read the manifest first and check report ID, data class, period, cutoff,
release role, definition and target sets, files, data rows and suppression.
If a check fails, stop and ask for a corrected Pack.

Draft the monthly CEO letter, about 400 words before the numbers table.
Start with a factual headline, then a line with "MODEL data" (for MODEL
output), the report ID and the month. Use these headings in this order:
The month in three sentences; What moved; What needs a decision;
Open questions; Numbers used in this letter.

Quote Display columns exactly and counts as they stand. In sentences you
may write a change's sign as a word ("rose 25.2%", "fell 1.8 points").
Compare in words only. Create no new number.
Keep every relevant not-rated reason and the arrival coverage visible.

Offer at most three yes-or-no decisions, each with a role owner. Use the
decision questions below where they are given. A number inside a decision
question is a proposal: keep it word for word and cite it as
"Prompt (decision question)". Never present a proposal as agreed.

Separate observations from readings ("One possible reading is ...").
No cause is confirmed unless I tell you its owner has confirmed it.
Use customer codes and roles only.

In "Numbers used in this letter" give every number as written, its
meaning, Pack file, row key and field. Then stop; I will run P-06.

Decision questions from the CEO (leave blank if none):
[PASTE THE QUESTIONS HERE]
```

**A good result.** The headline tells the CEO what changed, without inventing a cause. The decisions follow from the numbers. The CFO can find every number in the Pack without redoing a calculation.

**Human check.** Confirm the report, the changes, the arrival coverage, the not-rated reasons and the owners. Run P-06. The CFO checks the whole draft before the CEO edits and signs.

## P-02 Owner follow-up

**Purpose.** Turn the decisions of the signed letter into one short note per owner.

**When.** After signature, once the decisions and agreed next steps are known.

**Upload.** The same nine files. Paste the approved decisions and next steps, with names and signatures removed.

**Prompt to paste**

```text
Use the uploaded Claude Pack and the approved decisions below. The
decisions are task context, not evidence for numbers. Check the manifest
and the completeness of the Pack first.

Write one short note per decision owner (a role, not a name), with these
parts: To; Decision; Supporting numbers; Agreed next step; Still open.
Repeat the approved decision accurately. Supporting numbers come only
from this Pack: Display columns exactly, counts as they stand, each with
file, row key and field.

A number inside an approved decision, such as an agreed deadline, is part
of the decision: keep it word for word and cite it as "Approved decision".
Invent no commitment, deadline, approval or cause. If a role has no
agreed next step, write [MISSING: the agreed next step for this role]
under Still open.

Keep the report ID, period, data class, any relevant not-rated reason and
the arrival coverage where it applies. Mark MODEL output "MODEL data".
Do not send anything.

Approved decisions and next steps:
[PASTE THE APPROVED TEXT HERE]
```

**A good result.** Each owner gets the decision, the numbers behind it and the agreed step. A signed question does not turn into a promise nobody made.

**Human check.** Compare each note with the signed letter, confirm owner and next step and resolve every marker. A person chooses the recipients and sends the notes.

## P-03 Board pack summary

**Purpose.** Condense the released month for a board discussion without losing its qualifications.

**When.** After release, for a meeting that uses the same report and definitions.

**Upload.** The nine files. State the focus of the discussion in words; do not add a slide deck as evidence.

**Prompt to paste**

```text
Prepare a concise board summary from the uploaded Claude Pack. Check the
manifest, files, data rows, report ID, data class, dates, definitions,
targets and suppression first. State the report ID and period; mark MODEL
output "MODEL data".

Sections: Management observation; Performance against plan; Decisions
requested; Limits of the evidence; Numbers used.

Cover the main movement, every critical result and the relevant watch
results. Keep not-rated reasons visible and show the arrival coverage.
Quote Display columns exactly and counts as they stand. Compare in words
only; no totals, ratios, rounded figures or forecasts of your own. For
history, use the released trend rows with their own report IDs.

Frame decisions as yes-or-no questions with role owners. Label readings
as readings. A cause is confirmed only if I say its owner confirmed it.
Say what suppressed detail prevents you from saying. No names.

Trace every number in Numbers used by file, row key and field.
This is a draft for the CFO.

Focus of the discussion (optional):
[ENTER A FOCUS OR LEAVE BLANK]
```

**A good result.** The board sees the movement, its qualification and the choice in front of it, without a new calculation or a forecast nobody released.

**Human check.** Confirm that the summary keeps the CFO's released view and the line between facts, readings and decisions. Check every figure before it goes out.

## P-04 Branch review

**Purpose.** Prepare a fact-based conversation with one branch about its released results.

**When.** After release, when an owner wants questions for a branch, not a new branch score.

**Upload.** The nine files. Name one BranchCode in the prompt.

**Prompt to paste**

```text
Prepare a branch review for BranchCode [ENTER CODE] from the uploaded
Claude Pack. Check the manifest and the full Pack first. If the branch is
not in the Pack, say so and stop.

State report ID, period and data class. Sections: Observations; Questions
for the branch; Proposed next step; Limits of the evidence; Numbers used.
Mark MODEL output "MODEL data". Use the branch code and roles only.

Quote the branch's Display columns exactly and its counts as they stand.
Do not derive a branch rate, share or month-on-month change that the Pack
does not hold; the trend file is company history, not branch history.
Compare branches in words only where their bases match.

Do not turn a company status into a branch status. Ask what the records
show before asking why. No judgment of employees, no requests for records.
Label proposed steps as proposals with role owners. Trace every number to
file, row key and field.
```

**A good result.** The questions stay with the branch's own numbers. A count of late closes stays a count; it does not become an invented branch percentage or a verdict on a person.

**Human check.** Confirm the branch code and every count. The branch owner checks explanations in CargoWise; the CFO checks any financial reading.

## P-05 Customer meeting brief

**Purpose.** Prepare a customer meeting from a released reporting-customer row, without names or individual records.

**When.** After release, for a reporting customer that has its own row in the Pack.

**Upload.** The nine files. Enter the ReportingCustomer code. Do not upload invoices, correspondence or shipment lists.

**Prompt to paste**

```text
Prepare a meeting brief for ReportingCustomer [ENTER CODE] using only the
uploaded Claude Pack. Check the manifest, completeness and suppression
first. If the code is missing or merged into OTHER, say that the Pack does
not support a separate brief and stop. Do not reconstruct the row.

Sections: Observations; Questions to establish the facts; Proposed
discussion points; Limits of the evidence; Numbers used. State report ID,
period and data class; mark MODEL output "MODEL data".

Quote the customer's Display columns exactly and its house count as it
stands. Do not compute an overdue share, a revenue share, a yield or a
change over time. Keep finance-period results apart from cutoff
receivables. Use the code throughout; OTHER is not a customer.

Keep explanations as questions or labeled readings. Assert no service
failure, delivery promise, price commitment or individual conduct.
Trace every number to file, row key and field. End with one proposed next
step and its role owner, for a person to approve. Make no commitment.
```

**A good result.** The brief equips someone to ask good questions and respects what the totals cannot tell.

**Human check.** Confirm the customer code in CargoWise, the audience and each discussion point. Check every figure before the meeting.

## P-06 Draft check

**Purpose.** Find unsupported numbers, wrong units and claims that go beyond the Pack before the CFO reads the draft.

**When.** After P-01, and again after any edit that changes a number, a comparison, a deadline or an explanation.

**Upload.** The same nine files used for the draft. Paste the draft as the text to check, not as evidence.

**Prompt to paste**

```text
Check the draft below against the uploaded Claude Pack. Start with the
manifest and completeness checks. The draft is not a source.

Find every number in the draft, including numbers written as words,
dates, counts and deadlines. Report IDs, message codes and labels that
contain a numeral (such as "Receivables 30+ days late") are structure,
not figures; list them once after the table.

Return a table with exactly these columns:
Every number in the draft | Pack source (file and row) or NOT IN PACK |
Period and unit correct: Yes/No | Points or percent correct: Yes/No |
Reading labeled as a reading: Yes/No

Give the field with each source and use the right row key, not just any
row that holds the same digits. Display columns must match exactly; a
change in a sentence may show its sign as a word and "pts" as "points",
with identical digits. For a number taken from a decision question in
the prompt, write "Prompt (decision question)" as the source and check
that it is quoted word for word and presented as a proposal. Any other
number without a Pack source is NOT IN PACK. For a count or an amount,
answer Yes in the points-or-percent column unless a wrong rate is claimed.
Answer Yes in the reading column when the sentence is an observation or a
proposal, or when its explanation is labeled as a reading.

After the table, check: MODEL labeling, not-rated reasons, arrival
coverage, suppression, role owners, open markers, cause claims and any
unsupported statement without a number. Do not repair a figure by
arithmetic. Give a concrete reason for every problem.

End with exactly one verdict: Ready for CFO check, or Return for
correction. An open [MISSING] marker or a NOT IN PACK number means Return
for correction. This check does not replace the CFO's review and does not
approve sending.

Draft to check:
[PASTE THE DRAFT HERE]
```

**A good result.** Every number has a source or a clear failure. The verdict follows the evidence, not the fluency of the prose.

**Human check.** The CFO opens the cited cells and reads the letter sentence by sentence. Resolve every failure, keep the check with the draft and get the CEO's signature before a person sends the letter.

---

An independent work product of Gandolfi Insight. It is not a Kinward Freight document and carries no Kinward Freight logo.

All figures in this package are MODEL data for a fictional forwarder (company code USMODEL). They show how the system works, not anyone's results.

CargoWise One is a trademark of WiseTech Global. Microsoft, Access and Excel are trademarks of Microsoft Corporation. Claude is a trademark of Anthropic.
