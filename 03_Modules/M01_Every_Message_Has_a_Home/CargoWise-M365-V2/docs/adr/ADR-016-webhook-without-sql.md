# ADR-016 · The webhook checks and wakes, and knows no SQL (proposed in C5)

- **Status:** proposed in increment C5; for review in EM17 (Reviewer B)
- **Context:**
  - Design 0.4 gives the webhook one always-ready instance and no SQL. Graph counts a notification as delivered on a
    2xx within 3 seconds and validates each URL with a token it expects back within 10 seconds; a slow endpoint gets
    its notifications delayed and then dropped (Microsoft's documentation, checked November 29, 2026).
  - Without SQL the webhook cannot look up which subscription IDs are V2's: they change whenever a subscription is
    created again.
  - Engineering Standard 5 asks for clientState in constant time and for a replay that starts at most one delta run.
- **Decision:**
  - A mailbox's clientState is an HMAC-SHA256 of the tenant and the mailbox's business code under one secret from Key
    Vault. The webhook compares a notification's clientState in constant time with every registered mailbox's, so the
    notification names its mailbox, and its resource must be a message of that same mailbox.
  - The tenant must be Kinward Freight's; resource data is refused.
  - The webhook answers 202 after it queued the wake-ups, and 503 only when Service Bus refused them. A refused
    notification is alarmed and still answered 202.
  - A wake-up carries the mailbox, a reason and a time. Its message ID is a hash of its cause, so Service Bus's duplicate
    detection drops a repeat within its window; a later repeat starts one delta run, which the journal makes harmless.
  - The notification URL carries the secret's generation (`?v=` and eight hex characters of its hash), so after a
    rotation the keeper replaces the subscriptions instead of renewing them.
- **Consequences:**
  - Adding a mailbox needs no change to the webhook, only to `EMH_MAILBOXES`.
  - A rotation brings `webhook.client_state` alarms for up to three days, while the old subscriptions run out
    (superseded in C5 v2, below).
  - The webhook is anonymous at the Functions level; its checks are V2's.
- **Rejected:** a function key in the notification URL, which Graph stores and logs as part of the URL; a table of
  subscription IDs, which the webhook could only read from SQL; one clientState for all mailboxes, which would let a
  notification for one mailbox wake another.

## Addendum, C5 v2 (reviews EM17 and EM18)

- **Resources as Microsoft documents them** (EM17 G-F61): the webhook accepts `users/{id}/messages/{id}`,
  `users/{id}@{tenant}/messages/{id}` with Kinward Freight's tenant, the OData key form `Users('{id}')/Messages('{id}')` and a
  mail folder between them. The user ID still has to be the mailbox the clientState names.
- **Refusals before the clientState matched are notices** (EM17 G-F63): `webhook.tenant` and `webhook.client_state`
  have severity 3 and alert only when one code repeats more than a threshold within an hour, because anyone who knows
  the URL can cause them. A refusal after the clientState matched stays at severity 2.
- **A rotation without refusals** (EM18-17): Graph cannot change a subscription's clientState and documents a 409 for
  a second subscription of the same resource and change type. So the webhook accepts the previous secret while a
  rotation runs (`EMH_CLIENT_STATE_SECRET_PREVIOUS`, read only when Bicep's `clientStatePrevious` is true), the keeper
  shortens each subscription of the earlier generation to end within an hour, and it creates the new one once Graph
  accepts it; a 409 meanwhile is waiting, not a failure.
- **The validation token stays out of stored requests** (EM17 G-F67): Graph puts it in the query, and the Functions
  host records requests outside V2's redaction, so a workspace transformation cuts the query from request URLs before
  they are stored.

