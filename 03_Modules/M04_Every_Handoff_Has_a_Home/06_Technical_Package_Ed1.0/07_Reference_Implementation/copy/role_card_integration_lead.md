# Role card: Customer and Partner Integration Lead

One page. PROPOSAL. Names stay OPEN until the sponsor names them at G0.

**Reports to.** The North America operating sponsor, who can authorize the test and pause publication. Not IT and not a branch manager.

**Deputy.** Named at the same time as the Lead. Without a named Lead and deputy, the account manager does not make the invitation.

**Purpose.** Make the promise on the shipper card true for one customer, one pickup partner and one order. Prove it with evidence.

## Owns, from discovery through live support of the pilot

- **The promised outcome.** Saved and Picked up as the prospectus states them. Nothing more.
- **Onboarding.** The customer and the pickup partner for the pilot scope.
- **The supported-channel register.** Which customer channel and which partner path may carry what (exports/channel_register.csv).
- **The first Kinward Freight test, H0.** Its script, its evidence record and its readout.
- **Exception routing.** Every missing, conflicting or overdue handoff has one work item, an owner, a deputy and a due time. The desks do the work. The Lead owns that the item exists and is seen.
- **The pilot readout** to the sponsor.

## May

- Pause publication for the pilot scope through the agreed procedure. Resume it once the cause is fixed and recorded.
- Change the supported-channel register after a path passes or fails at H0.

## May not

| Decision | Stays with |
|---|---|
| The customer relationship and the invitation | Account manager |
| Accepting the order, an amendment or a booking. Choosing between conflicting actual events. Operational exceptions. | Duisburg export and Houston import desks |
| Credentials, entitlements, connections and any write. The publication store. A new production EDI profile. | IT and the CargoWise integration team |
| Invoice release and billing visibility | Finance |

The full register is exports/decision_register.csv.

## Measures for the pilot

Kinward Freight sets the baseline and every time window. The design promises the mechanism, not a number.

1. **Receipt before booking.** Share of in-scope orders saved for the right organization before the first booking confirmation.
2. **Evidenced pickups or owned exceptions.** Share of physical pickups with a verified milestone or with one open work item inside the agreed window.
3. **Duplicate notices.** Notices beyond one per fact. Any duplicate pauses publication.
4. **Access across organizations.** Reads that returned another organization's record. Any such read pauses publication.

## Operating boundary

One shipper organization, one consignee, one 40-foot high-cube container per order, the truck leg first and whichever path each partner can already use. Daytime coverage with the Duisburg and Houston desks is proposed. Hours and deputies are OPEN with branch operations.

## Pause procedure (PROPOSAL, Kinward Freight agrees the final steps)

1. The Lead, the deputy or the sponsor records the pause with its reason.
2. The desk tells the customer through the approved channel.
3. IT confirms that nothing more is published for the scope.
4. The owner fixes the cause and records the fix.
5. The Lead resumes under the agreed procedure. Pending rows use the original retry tokens. IT confirms downstream deduplication (OP-06).
