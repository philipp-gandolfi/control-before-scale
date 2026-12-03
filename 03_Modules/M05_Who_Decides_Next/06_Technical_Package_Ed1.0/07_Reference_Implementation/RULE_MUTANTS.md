# Rule mutants

Run on 2026-12-01 with Python 3.13.18. Command: `python tools/rule_mutants.py --write`.

Each mutant breaks one business rule in a scratch copy of `src/` and runs the whole suite. A mutant is killed when at least one test fails. A surviving mutant would mean a rule that no test pins down; the build treats it as a failure.

**Result: 108 of 108 mutants killed.**

| ID | Rule the mutant breaks | File | Change | Result | First failing test |
|---|---|---|---|---|---|
| M01 | Only a Pricing Approver issues a firm quote | authority.py | `if not roster.holds(actor, "PRICING_APPROVER"):` to `if False:` | killed | test_dr01_author_is_not_an_approver |
| M02 | A budgetary estimate is never a firm quote | authority.py | `if quote.kind != "firm":` to `if False:` | killed | test_dr01_budget_estimate_is_not_firm |
| M03 | Required charges must be on the quote | authority.py | `if quote.missing_charges:` to `if False:` | killed | test_dr01_missing_surcharge_blocks |
| M04 | The author cannot approve the exception on the same quote | authority.py | `if quote.price_exception and quote.author == actor:` to `if False:` | killed | test_dr01_author_cannot_approve_own_exception |
| M05 | Issued version and calculation are read back before release | authority.py | `if not (quote.calculation_ref and quote.read_back):` to `if not quote.calculation_ref:` | killed | test_dr01_unread_version_blocks |
| M06 | Commercial commitments stay inside the delegation | authority.py | `if amount_usd > limit:` to `if False:` | killed | test_dr02_account_owner_above_delegation |
| M07 | The commercial limit is inclusive | authority.py | `if amount_usd > limit:` to `if amount_usd >= limit:` | killed | test_dr02_limit_is_inclusive |
| M08 | Required charges are derived from the quote book | orders.py | `if code not in {c.code for c in charges})` to `if False)` | killed | test_dr01_missing_surcharge_blocks |
| M09 | Only the Order Acceptance Holder accepts | authority.py | `if not roster.holds(actor, "ORDER_ACCEPTANCE", f"desk:{desk}"):` to `if False:` | killed | test_dr04_intake_cannot_accept |
| M10 | An open conflict blocks acceptance | authority.py | `if order.open_conflicts:` to `if False:` | killed | test_dr04_conflict_blocks |
| M11 | Acceptance needs an issued quote version | authority.py | `if quote is None or quote.status != "issued":` to `if quote is None:` | killed | test_dr04_withdrawn_version_blocks |
| M12 | The order must cite the accepted quote version | authority.py | `!= (quote.quote_id, quote.version):` to `!= (quote.quote_id, order.fields.get("quote_version")):` | killed | test_dr04_other_version_blocks |
| M13 | An expired quote cannot be accepted | authority.py | `if local_day > quote.valid_through:` to `if False:` | killed | test_dr04_expired_quote_escalates |
| M14 | The last valid day still counts | authority.py | `if local_day > quote.valid_through:` to `if local_day >= quote.valid_through:` | killed | test_dr04_last_valid_day_accepts |
| M15 | A scope difference goes back to Pricing | authority.py | `if differing:` to `if False:` | killed | test_dr04_equipment_change_goes_to_pricing |
| M16 | A different value on a second channel opens a conflict | orders.py | `if ours != theirs and not any(` to `if False and ours != theirs and not any(` | killed | test_replay_prints_every_step |
| M17 | A receipt after acceptance does not reopen the order | orders.py | `if candidate.acceptance is not None:` to `if False:` | killed | test_receipt_after_acceptance_is_linked_not_reopened |
| M18 | The same receipt is linked once | orders.py | `if any(r.id == receipt.id for r in candidate.receipts):` to `if False:` | killed | test_same_receipt_twice_is_ignored |
| M19 | The accepting desk opens the shipment | authority.py | `if not roster.holds(actor, "ORDER_ACCEPTANCE", f"desk:{desk}"):` to `if False:` (occurrence 2) | killed | test_open_shipment_only_accepting_desk |
| M20 | No shipment before acceptance | authority.py | `if order.acceptance is None:` to `if False:` | killed | test_open_shipment_needs_acceptance |
| M21 | Only the Shipment Owner confirms the booking | authority.py | `if actor != shipment.owner:` to `if False:` | killed | test_dr05_deputy_cannot_confirm_before_accepting |
| M22 | Booking waits for the accepted order | authority.py | `if not shipment.order_accepted:` to `if False:` | killed | test_dr05_booking_waits_for_acceptance |
| M23 | Carrier confirmation must match job and leg | authority.py | `if confirmation.get("shipment") != shipment.id or confirmation.get("le...` to `if False:` | killed | test_dr05_confirmation_for_other_job |
| M24 | A charge to the customer is a commercial decision | authority.py | `if customer_pays:` to `if False:` | killed | test_dr06_customer_paid_above_limit_both |
| M25 | Recovery spend stays inside the holder's own limit | authority.py | `if amount_usd > (limit or 0):` to `if False:` | killed | test_dr06_owner_above_limit_goes_to_desk_lead |
| M26 | The recovery limit is inclusive | authority.py | `if amount_usd > (limit or 0):` to `if amount_usd >= (limit or 0):` | killed | test_dr06_owner_at_limit |
| M27 | Only an evidence checker verifies partner evidence | authority.py | `if roster.holds(actor, "INLAND_EVIDENCE", scope) or roster.holds(actor...` to `if True:` | killed | test_dr07_other_desk_refused |
| M28 | Evidence must name this shipment | shipments.py | `elif named_shipment is not None and named_shipment != shipment.id:` to `elif False:` | killed | test_R02_wrong_pickup_is_quarantined |
| M29 | Evidence must name this booking | shipments.py | `if named_booking is not None and named_booking != shipment.booking:` to `if False:` | killed | test_wrong_booking_ref |
| M30 | Evidence must name this container | shipments.py | `if event.container != shipment.container:` to `if False:` | killed | test_R02_wrong_pickup_is_quarantined |
| M31 | Evidence must name this leg | shipments.py | `if event.leg is not None and event.leg != leg.id:` to `if False:` | killed | test_wrong_leg |
| M32 | Evidence must come from the assigned partner | shipments.py | `if event.source != (leg.partner if expected_source == "leg_partner" el...` to `if False:` | killed | test_unassigned_source |
| M33 | Evidence must happen at the leg's location | shipments.py | `if event.location != (leg.origin if side == "from" else leg.destination):` to `if False:` | killed | test_wrong_place |
| M34 | An actual cannot be later than its receipt | shipments.py | `if event.actual > event.received:` to `if False:` | killed | test_actual_after_receipt |
| M35 | Milestones arrive in order | shipments.py | `if before is None or event.actual < before.actual:` to `if False:` | killed | test_exception_on_leg_without_cutoff_uses_business_time |
| M36 | Only verified evidence changes the shipment | shipments.py | `if verdict.status != "VERIFIED":` to `if False:` | killed | test_R02_wrong_pickup_is_quarantined |
| M37 | A feed in error is not healthy | shipments.py | `return not self.in_error and now - self.last_heartbeat` to `return now - self.last_heartbeat` | killed | test_feed_in_error_is_dead_even_with_a_fresh_heartbeat |
| M38 | Only the current Shipment Owner speaks for the shipment | authority.py | `if actor != shipment.owner:` to `if False:` (occurrence 2) | killed | test_dr08_account_manager_is_not_operational_voice |
| M39 | Only intake sends a receipt notice | notices.py | `if not self.roster.holds(sender, "ORDER_INTAKE"):` to `if False:` | killed | test_receipt_notice_only_from_intake_and_only_the_order_state |
| M40 | Commercial content goes through the Account Owner | notices.py | `if commercial or MONEY.search(f"{last_verified} {underway}"):` to `if False:` | killed | test_R05_commercial_content_blocked |
| M41 | The update states the last verified fact | notices.py | `if last_verified != verified_fact:` to `if False:` (occurrence 2) | killed | test_R05_unverified_fact_blocked |
| M42 | The next update time lies in the future | notices.py | `if next_update_at is None or next_update_at <= at:` to `if next_update_at is None:` | killed | test_next_update_must_be_in_the_future |
| M43 | A second draft on the same fact goes to review | notices.py | `if earlier.sender == sender and earlier.content == notice.content:` to `if True:` | killed | test_R05_second_draft_goes_to_review |
| M44 | The sender approves the draft | notices.py | `if approver != notice.sender:` to `if False:` | killed | test_notice_needs_sender_approval |
| M45 | A notice goes out once | notices.py | `if notice.state == "SENT":` to `if False:` | killed | test_R05_retry_creates_no_second_fact |
| M46 | Only the owner sends a handover | work.py | `if sender != shipment.owner:` to `if False:` | killed | test_only_the_owner_sends |
| M47 | The read-back must match the checklist | work.py | `if read_back != handover.checklist:` to `if False:` | killed | test_read_back_must_match |
| M48 | An expired handover cannot be accepted | work.py | `if handover.state != "SENT":` to `if False:` | killed | test_accepted_handover_cannot_be_accepted_again |
| M49 | The window expires into interim custody | work.py | `if handover.state == "SENT" and now > handover.window_end:` to `if False:` | killed | test_GR01_expiry_with_both_leads_away_goes_to_branch_operations |
| M50 | Acceptance at the window end still counts | work.py | `if handover.state == "SENT" and now > handover.window_end:` to `if handover.state == "SENT" and now >= handover.window_end:` | killed | test_R03_acceptance_at_the_window_end_counts |
| M51 | An unavailable receiver cannot accept | authority.py | `if not roster.is_available(actor):` to `if False:` | killed | test_unavailable_receiver_refused |
| M52 | A handover is accepted by its addressee | authority.py | `if handover.to_person and actor not in (handover.to_person, duty):` to `if False:` | killed | test_dr09_addressed_to_another |
| M53 | The receiver must be qualified on the receiving desk | authority.py | `if actor != duty and not roster.qualified_owner(actor, handover.to_desk):` to `if False:` | killed | test_dr09_unqualified_receiver |
| M54 | Only the Duty Lead or Desk Lead assigns | authority.py | `if not _is_lead(roster, actor, desk):` to `if False:` | killed | test_dr10_specialist_cannot_assign |
| M55 | Work goes to an available assignee | authority.py | `if not roster.is_available(assignee):` to `if False:` | killed | test_dr10_unknown_assignee |
| M56 | Work goes to a qualified assignee | authority.py | `if not roster.qualified_owner(assignee, desk):` to `if False:` | killed | test_dr10_unqualified_assignee |
| M57 | Only a lead records an absence | authority.py | `if _is_lead(roster, actor, desk): return _allow("the desk's lead recor...` to `if True: return _allow("the desk's lead records the absence")` | killed | test_absence_not_recorded_by_peer |
| M58 | An absent assignee's task goes to the Duty Lead | work.py | `if task.assignee in self.groups or not self.roster.is_available(task.a...` to `if task.assignee in self.groups:` | killed | test_absent_assignee_hands_the_task_to_the_duty_lead |
| M59 | A finished task does not swallow a new one | work.py | `if task.dedupe_key == dedupe_key and task.state != "DONE":` to `if task.dedupe_key == dedupe_key:` | killed | test_dedupe_opens_new_after_done |
| M60 | Only the task owner closes the task | work.py | `if actor != self.owner_of(task):` to `if False:` | killed | test_close_needs_owner_and_evidence |
| M61 | A task closes with evidence | work.py | `if not evidence:` to `if False:` | killed | test_close_needs_owner_and_evidence |
| M62 | Overdue means past the due time | work.py | `if t.state != "DONE" and now > t.due]` to `if t.state != "DONE"]` | killed | test_overdue_goes_to_the_duty_lead |
| M63 | A task due now is not yet overdue | work.py | `if t.state != "DONE" and now > t.due]` to `if t.state != "DONE" and now >= t.due]` | killed | test_task_due_now_is_not_yet_overdue |
| M64 | Regulated release stays with the authorized customs route | authority.py | `if not roster.holds(actor, "TRADE_RELEASE"):` to `if False:` | killed | test_dr11_owner_cannot_release |
| M65 | The file operator cannot record its regulated release | authority.py | `if actor in shipment.operators():` to `if False:` | killed | test_dr11_operator_with_trade_mandate_refused |
| M66 | Only the Shipment Owner releases the POD | authority.py | `if actor != shipment.owner:` to `if False:` (occurrence 3) | killed | test_dr12_non_owner_refused |
| M67 | The POD is verified before release | authority.py | `if shipment.pod_state != "VERIFIED":` to `if False:` | killed | test_dr12_unverified_pod_refused |
| M68 | Only the billing preparer marks an event ready | authority.py | `if roster.holds(actor, "BILLING_PREPARER"):` to `if True:` | killed | test_dr13_operations_cannot_mark_ready |
| M69 | Only a Finance Approver releases | authority.py | `if not roster.holds(actor, "FINANCE_RELEASE"):` to `if False:` | killed | test_dr14_operations_cannot_release |
| M70 | The file operator cannot release its invoice | authority.py | `if actor in shipment.operators():` to `if False:` (occurrence 2) | killed | test_dr14_finance_operator_refused |
| M71 | Only a billing-ready event is released | authority.py | `if event.state != "READY":` to `if False:` | killed | test_dr14_event_not_ready |
| M72 | The invoice goes to the authorized billing contact | authority.py | `if recipient not in billing_contacts:` to `if False:` | killed | test_dr14_unintended_recipient |
| M73 | A credit note stays inside the Finance limit | authority.py | `if amount_usd > (roster.limit(actor, ("FINANCE_RELEASE",)) or 0):` to `if False:` | killed | test_dr15_credit_above_limit_to_controller |
| M74 | The freight event needs the accepted order | billing.py | `if shipment.order_accepted:` to `if True:` | killed | test_unaccepted_order_has_no_freight_event |
| M75 | A released POD still counts as verified | billing.py | `if shipment.pod_state in ("VERIFIED", "RELEASED"):` to `if shipment.pod_state == "VERIFIED":` | killed | test_R04_replay_outcomes |
| M76 | Accruals must match within tolerance | billing.py | `abs(line["invoiced"] - line["accrued"]) > line["tolerance_usd"]` to `abs(line["invoiced"] - line["accrued"]) > line["tolerance_usd"] * 10` | killed | test_accruals_within_tolerance |
| M77 | The accrual tolerance is inclusive | billing.py | `abs(line["invoiced"] - line["accrued"]) > line["tolerance_usd"]` to `abs(line["invoiced"] - line["accrued"]) >= line["tolerance_usd"]` | killed | test_accruals_within_tolerance |
| M78 | Readiness is recorded once; a released event stays released | billing.py | `if event.state != "OPEN":` to `if False:` | killed | test_first_readiness_time_stands |
| M79 | An invoice event is released once | billing.py | `if event.state == "RELEASED":` to `if False:` | killed | test_R04_release_is_once |
| M80 | Holidays are not business days | deskclock.py | `return day.weekday() in self.business_days and day not in self.holidays` to `return day.weekday() in self.business_days` | killed | test_named_holiday_moves_the_window |
| M81 | The desk closes at closing time | deskclock.py | `return self.opens <= local.time() < self.closes` to `return self.opens <= local.time() <= self.closes` | killed | test_desk_is_closed_at_closing_time |
| M82 | A window that ends at closing time stays on the same day | deskclock.py | `if remaining <= available:` to `if remaining < available:` | killed | test_exactly_to_closing |
| M83 | Fixed offsets are valid only inside the MODEL window | deskclock.py | `if not self.valid_from <= local.date() <= self.valid_through:` to `if False:` | killed | test_clock_refuses_outside_window |
| M84 | An absent person is unavailable | roster.py | `return person_id in self.people and person_id not in self._away` to `return person_id in self.people` | killed | test_unavailable_receiver_refused |
| M85 | An unavailable holder hands the mandate to the deputy | roster.py | `if self.is_available(mandate.holder):` to `if True:` | killed | test_GR01_absence_with_nobody_to_take_custody_is_refused_and_moves_not... |
| M86 | An unavailable deputy is not named | roster.py | `if mandate.deputy and self.is_available(mandate.deputy):` to `if mandate.deputy:` | killed | test_GR01_absence_with_nobody_to_take_custody_is_refused_and_moves_not... |
| M87 | A lane opens only with receiving Duty Lead cover | roster.py | `if mandate and mandate.kind == "DUTY_LEAD" and mandate.holder and mand...` to `if mandate:` | killed | test_lane_refused_without_cover_or_fallback |
| M88 | Critical mandates need a deputy | roster.py | `if critical and not deputy:` to `if False:` | killed | test_office_script_parity |
| M89 | Holder and deputy are two people | roster.py | `if primary and primary == deputy:` to `if False:` | killed | test_office_script_parity |
| M90 | Limit mandates carry a limit | roster.py | `if kind in LIMIT_KINDS and not limit:` to `if False:` | killed | test_office_script_parity |
| M91 | A past review date is flagged | roster.py | `elif review_day < today:` to `elif False:` | killed | test_office_script_parity |
| M92 | Incompatible mandates never sit with one person | roster.py | `if pair["a"] in held[person] and pair["b"] in held[person]:` to `if False:` | killed | test_office_script_parity |
| M93 | Interim custody passes to Branch Operations when both leads are away | roster.py | `, ("BRANCH_OPERATIONS", f"branch:{branch_of(desk)}")` to `` | killed | test_GR01_duty_lead_going_home_sick_hands_files_to_someone |
| M94 | Without receiving cover the sender keeps custody | work.py | `if custodian is None:` to `if False:` | killed | test_GR01_no_cover_is_logged_once_and_custody_moves_when_someone_returns |
| M95 | Absence cover never assigns nobody | work.py | `if interim is None:` to `if False:` | killed | test_GR01_absence_with_nobody_to_take_custody_is_refused_and_moves_not... |
| M96 | An event must name this shipment or its booking | shipments.py | `if named_shipment is None and named_booking is None:` to `if False:` | killed | test_GR04_event_without_shipment_or_booking_is_quarantined |
| M97 | Billing reads the event's own shipment | billing.py | `if shipment is not self.shipments.get(event.shipment_id) or missing_pr...` to `if missing_prerequisites(event, shipment):` | killed | test_GR02_readiness_uses_the_event_shipment |
| M98 | Charges must sit inside the accepted quote | billing.py | `if any((c.code, c.amount) not in self.scope[event.id] for c in event.c...` to `if False:` | killed | test_GR06_missing_accrual_and_unquoted_charge_block_ready |
| M99 | A missing accrual is a mismatch | billing.py | `if not line or abs(` to `if line and abs(` | killed | test_accruals_within_tolerance |
| M100 | Release checks the event's own shipment | billing.py | `if shipment is not own:` to `if False:` | killed | test_GR02_operator_cannot_release_by_citing_another_file |
| M101 | Release rechecks the event's evidence | billing.py | `if missing_prerequisites(event, own):` to `if False:` | killed | test_GR02_release_rechecks_the_event_evidence |
| M102 | The customer fact comes from the record, not the drafter | notices.py | `verified_fact = record_fact(shipment)` to `verified_fact = last_verified` | killed | test_R05_unverified_fact_blocked |
| M103 | An amount of money makes a draft commercial | notices.py | `if commercial or MONEY.search(f"{last_verified} {underway}"):` to `if commercial:` | killed | test_GR05_an_amount_in_the_text_is_commercial |
| M104 | An escalation never names the refused actor | authority.py | `if lead and lead != actor:` to `if lead:` | killed | test_GR03_desk_lead_above_own_limit_escalates_upward_not_to_self |
| M105 | A customs specialist who operated the file is referred to the broker | authority.py | `other = roster.mandate_deputy(actor, "TRADE_RELEASE", "entries:HOU")` to `pass` | killed | test_dr11_operator_with_trade_mandate_refused |
| M106 | A large credit note waits for the named controller | authority.py | `return (controllers[0], False) if controllers else (None, False)` to `return (None, False)` | killed | test_controller_unavailable_credit_note_waits_for_the_controller |
| M107 | A receipt notice states the order's own state | notices.py | `if last_verified != verified_fact:` to `if False:` | killed | test_receipt_notice_only_from_intake_and_only_the_order_state |
| M108 | Yes or true marks a critical mandate | roster.py | `in ("yes", "true")` to `== "yes"` | killed | test_GR07_python_accepts_true_as_critical |
