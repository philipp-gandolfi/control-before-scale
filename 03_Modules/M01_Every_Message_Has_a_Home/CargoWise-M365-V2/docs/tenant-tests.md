# Tenant tests for the effect writers (C7 v2)

Every effect writer of `src/emh/adapters/graph/writers.py` is off until its test below has passed in Kinward Freight's test
environment. Kinward Freight IT runs the tests. The pilot lead signs the result in `ACCEPTANCE.md`. Then the effect goes into the
app setting `EMH_WRITERS`, through the parameter file `writers` and a deployment (runbook, Mode change). An effect that
is not in `EMH_WRITERS` has no writer: its rows stay `shadow`, and nothing is written.

Run every test on a test mailbox with MODEL data, never on a pilot mailbox. Run it with the runtime identity and the
permissions of `docs/permissions.md`. Each test names the requests the writer makes. Each one passes only when every
criterion holds in 20 of 20 tries.

## Common to every writer

| # | Test | Pass |
|---|---|---|
| G1 | RBAC for Applications with `Application Mail.ReadWrite` on the pilot scope; one write to a control mailbox | the pilot mailbox accepts; the control mailbox answers 403 |
| G2 | `Prefer: IdType="ImmutableId"` on a message that is then moved | the ID that V2 kept still addresses the message after the move |
| G3 | the time from the writer's call to the first read that finds its effect (visibility, O18) | at most 5 seconds; if longer, the writer stays off and V2 raises `visibility_seconds` first |
| G4 | a call that the app's host cuts off (stop the function during the call) | the next sweep reads the effect back; Graph shows it once |
| G5 | 429 under load (`Retry-After`) | the row waits as long as Graph asks, at least, and Graph shows the effect once |

## Per writer

| Effect | Stage | Requests | Test | Pass |
|---|---|---|---|---|
| `category.set`, `category.remove` | L1 | `GET` and `PATCH /users/{id}/messages/{id}` (`categories`) | set the template's category on a message that carries a person's category; set it again; remove it; have a person add a category while V2 sets one | the person's categories stay, also the one added during the call (412, then a second call); the second set makes no `PATCH`; after the removal only the person's categories are left |
| `category.ensure` | none | `GET` and `POST /users/{id}/outlook/masterCategories` | create the template's categories in a mailbox without them; create one again | each one exists once, in its color; the second creation is refused (409) and raised as `effect.rejected` |
| `folder.ensure`, `folder.rename` | L3 | `GET /users/{id}/mailFolders/inbox/childFolders` with V2's extended property, `POST .../childFolders`, `PATCH /users/{id}/mailFolders/{id}` | make the template's folders; have a person rename one; ensure it again; rename it by V2 | the folder is found by its property after the person's rename, and none is made twice; a sibling with the same name is refused (409) |
| `folder.move`, `folder.move.reverse` | L3 | `GET /users/{id}/messages/{id}` (`parentFolderId`), `POST .../move` | move a message from the inbox; have a person move a second one first; reverse the first; time the walk of the pilot mailbox's folder tree | the first is in its folder and back in the inbox after the reversal; the second stays where the person put it, raised as `effect.superseded`; the walk ends well within the call timeout, or the writer stays off |
| `draft.create` | L2 | `POST /users/{id}/messages/{id}/createReply` with V2's property; `GET /users/{id}/messages` filtered by it | write a draft to a message whose body holds a marker line; have a person send it; read it again | the draft is a reply to the copy and holds the template's text and nothing else, no quote and no marker; after it is sent, the read still finds it once (the property survives the send); if not, the writer stays off |
| `scorecard.publish` | none | `PUT /drives/{id}/root:/{path}:/content`, `GET` and `PATCH /drives/{id}/items/{id}/listItem/fields` (`Title`) | publish week 50, then week 49 late, then week 51; stop the function between a page and the pointer | each week's page is at its path with its mark in `Title`; "latest" shows week 50 after week 49 and week 51 at the end; a stopped call is written again by the next sweep; `PUT` honors `If-Match`; `Sites.Selected` allows only the pilot site |

## What the tests answer

- O18 for each target: the visibility window, whether an absence is decisive, the call timeout, what a 429 returns.
- The draft's property after a send. If it does not survive, a sent draft reads as absent. The writer then stays off,
  because the dispatcher could write a second draft.
- `Title` on the scorecard library: writable through `listItem/fields`, kept when the page is written again.
- Which identity makes the master categories. Either the runtime identity gets `Application MailboxSettings.ReadWrite`
  on the pilot scope, or Kinward Freight's provisioning script makes them and `category.ensure` stays out of `EMH_WRITERS`.
