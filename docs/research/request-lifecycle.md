# The lifecycle of a NoviAPI request

Research asset for Gitea `minder/novitus-noviapi` issue #2, under map #1
("Wayfinder: what the thin transport layer owns").

**Question.** What is the authoritative account of a NoviAPI request's lifecycle,
and which parts of it are protocol truth, which are one firmware's observed
behaviour, and which are an integrator's policy choice?

**Why the split matters.** Per map #1, only the first two categories may become
this library's documented truth. The third belongs to a higher layer that the
"thin transport first" scoping decision put out of scope.

## Sources

| Tag | Source | Notes |
| --- | --- | --- |
| `SPEC` | `contracts/openapi/dist.json` | Vendored OpenAPI 3.0.3, `info.version` `1.0.4`, fetched 2026-03-25 from `https://noviapi.novitus.pl/dist.json`, sha256 pinned in `contracts/openapi/manifest.json`. Cited by JSON path, with `dist.json:<line>` where a single line carries the string. |
| `LIB` | `src/noviapi/` | This library: `models.py`, `client.py`, `exceptions.py`, `_hardware_polling.py`. |
| `LIBHW` | `docs/hardware-testing.md`, `tests/hardware/` | This library's own hardware knowledge. |
| `ADR` | `/home/minder/projekty/nukem2_again/docs/adr/ADR-0025-a-paragon-prints-only-after-its-sale-is-committed.md` | Consumer app, different repo, read-only. Its evidence table is measured on real hardware ("Edge beta box", four rounds, one real fiscal `/receipt`) — ADR:59-73, 249-253. |
| `CONS` | `/home/minder/projekty/nukem2_again/apps/fiscal_orchestration/drivers/noviapi.py` | Consumer driver, different repo, read-only. |

**Firmware provenance.** `SPEC` declares support for POINT 1.00, HD II Online
3.50, Deon Online 310, Bono Online 300, INFIS 1.30 (`info.description`). This
library has verified only POINT 1.00 (`docs/hardware-testing.md:33`). The `ADR`
names **no model and no firmware version** — only "the Novitus device" on the
"Edge beta box" (ADR:61-62). Every `F` row below is therefore *one unidentified
device*, and the ADR says so itself: "A firmware change that broke it would break
the assumption silently" (ADR:251-252).

## Categories

- **P — protocol truth.** The vendored contract states it.
- **F — firmware-observed.** A device did it; the contract does not promise it.
- **I — integrator policy.** Somebody chose it. Marked `[lib]` when this library
  chose it and `[cons]` when the consumer app did.

Counts: **80 facts — 43 P, 15 F, 22 I** (11 `[lib]`, 11 `[cons]`).

## The fact table

### The four verbs

| # | Fact | Cat | Source |
| --- | --- | --- | --- |
| P1 | Eleven document resources each expose exactly four operations: `POST` send, `PUT /{id}` confirm, `GET /{id}` check, `DELETE /{id}` cancel. Plus `/api/v1`, `/api/v1/token`, `/api/v1/queue` → 23 paths. | P | `SPEC` `paths` |
| P2 | The verbs' meanings are stated once, globally: GET generates/fetches a token and checks a sent command's status, POST sends commands for processing, PUT confirms a command "so that it may be executed", PATCH refreshes a token, DELETE removes the command with a given id from the database. | P | `SPEC` `tags.2.description` |
| P3 | `/api/v1` GET is an unauthenticated reachability probe; correct communication answers 200. | P | `SPEC` `paths./api/v1.get` (`security: []`) |
| P4 | Every other operation requires `Authorization: Bearer <token>`. | P | `SPEC` per-operation `parameters[0]` |

### Send

| # | Fact | Cat | Source |
| --- | --- | --- | --- |
| P5 | A successful POST answers **201** with a 32-character id, and the only status the 201 body may carry is **`STORED`**. | P | `SPEC` `components/responses/201` (`dist.json:12432`) → `components/schemas/created` (`status.enum == ["STORED"]`, `dist.json:5219-5221`) |
| P6 | 201 means "the command has been accepted and is awaiting confirmation". The device does **not** execute on send: "the fiscal printer does not execute the sent command immediately, but waits for confirmation that the command with the sent identifier is to be executed". | P | `SPEC` `components/responses/201.description` (`dist.json:12432`); `info.description` |
| P7 | **`STORED` is the one state the contract defines**: on accepting a command the printer puts it in the queue "assigning it the status *Stored*, that is, accepted and awaiting confirmation". | P | `SPEC` `info.description`; `created…status.description` = "Information that the command has been put into the database" (`dist.json:5219`) |
| P8 | The id is the only handle: 32 chars exactly, "needed for later querying of the document's status". | P | `SPEC` `request_obj.properties.id` (`minLength`/`maxLength` 32) |
| P9 | POST 400 = JSON parse or validation failure; code 7 `"JSON Parse Error"` with `parse_error{code,description,line}`, or code 8 `"JSON Validation Error"` with `errors[]` carrying **the first 10** field paths. | P | `SPEC` `components/schemas/parse` (`code.default == 7`); `examples/parse`, `examples/validation_exception` |
| P10 | POST 507 = no space in protected memory (example code 14). | P | `SPEC` `components/responses/507`, `schemas/no_space_in_protected_memory`, `examples/no_space_in_protected_memory` |
| F1 | **The submit is blind to paper.** With no paper loaded, send + confirm answered `201 STORED` + `200 CONFIRMED` in **47 ms**. | F | `ADR:66` |
| F2 | `STORED` never printed without a confirm — measured across four rounds including one real fiscal `/receipt`. | F | `ADR:249-251` |

### Confirm

| # | Fact | Cat | Source |
| --- | --- | --- | --- |
| P11 | Confirmation is what authorises execution: "After receiving the confirmation the printer executes the given command." The stated purpose is transmission certainty — "to ensure the security and certainty of executed transactions NoviApi requires confirmation of the sent command". | P | `SPEC` `info.description`; `paths./api/v1/{resource}/{id}.put.description` (all 11) |
| P12 | PUT 200 answers `{"request":{"id":…,"status":"CONFIRMED"}}`. **`CONFIRMED` is not a member of the lifecycle enum.** | P | `SPEC` `components/responses/200_confirmed` (`dist.json:12555`) → `schemas/confirmed` (`enum == ["CONFIRMED"]`) |
| P13 | **Only one command may be confirmed at a time** per NoviAPI server / POS station. Violating it answers **403**, and the token is destroyed: `{"exception":{"code":6,"description":"Multiple access denied. Token has been deleted, download a new one."}}`. | P | `SPEC` `components/responses/403.description` (`dist.json:12462`); `schemas/multiple_access_denied` (`dist.json:5633`); `examples/multiple_access_denied` |
| P14 | PUT 409 = a daily report is waiting in the queue; body is code 11 `"Waiting for execute daily report"` **plus `daily_report_id`**. | P | `SPEC` `components/responses/409` → `schemas/daily_report`; `examples/waiting_for_daily_report` |
| P15 | PUT 404 = no request with that id. | P | `SPEC` `components/responses/404` → `schemas/not_found` (example code 1) |
| F3 | A confirmed job blocked on paper stays `PENDING` **indefinitely** — 90 s, 60 polls, never terminal. | F | `ADR:69` |
| F4 | When paper is restored the parked job **prints itself**, with no resubmission, and a `jpkid` is assigned. | F | `ADR:70` |

### Check

| # | Fact | Cat | Source |
| --- | --- | --- | --- |
| P16 | GET `/{id}` is a **long poll**. Optional `timeout` query parameter in **milliseconds**. "The NoviApi server remembers the last status it returned for the command currently being processed. When a status-read request arrives with the `timeout` parameter, the server checks for the time given whether the command's status changed. The moment it detects a change it answers immediately. If the status does not change within the given time, the server returns the command's current status." Stated purpose: fewer requests. | P | `SPEC` `paths./api/v1/receipt/{id}.get.description` (`dist.json:547`) and the same text on all 11 resources (`dist.json:839, 1088, 1343, 1601, 1865, 2135, 2399, 2663, 2924`) |
| P17 | The check body carries **two independent status blocks**: `device.status` ∈ {`OK`,`ERROR`} and `request.status` ∈ the 6-value lifecycle enum. Nothing ties them together. | P | `SPEC` `schemas/get-2.properties == {device, request}`; `schemas/device_obj` |
| P18 | The lifecycle enum is exactly `STORED, QUEUED, PENDING, DONE, ERROR, UNKNOWN`, in that order, in all 8 copies of `request_obj`. | P | `SPEC` `schemas/request_obj.properties.status.enum` and `get-2…get-8`, `definitions-request_obj`, `get_definitions-request_obj*` |
| P19 | `request.error` "appears when the status is set to `ERROR`". | P | `SPEC` `schemas/error_obj.description` (`dist.json:5343`, and copies at `5398, 5480, 5495`) |
| P20 | `device.error` is a **separate object** (`error_dev_obj`) with the same shape and the same gloss, for the device-level `ERROR`. | P | `SPEC` `schemas/error_dev_obj` (`dist.json:5398`); `schemas/device_obj.properties.error` |
| P21 | **The check body's shape is resource-specific.** `receipt`/`invoice`/`nf_printout`/`lock` → `{status,id,jpkid,e_document,error}`; `daily_report` → `{status,jpkid,error}` (no `id`); `eft`/`graphic`/`configuration`/`direct_io` → `{status,id,error,response}`; `status` → `{status,id,response}` (**no `error`**). | P | `SPEC` `schemas/get-2` … `get-8` `.definitions.request_obj.properties` |
| P22 | `request.response` carries exactly one variant per resource: `eft` (get-4), `graphic` (get-5), `configuration` (get-6), `status` (get-7), `packet` (get-8). | P | `SPEC` `schemas/get-4…get-8.definitions.response_obj.properties` |
| P23 | **`e_document.status` is the only field in the whole contract that says whether something printed** — `printed`, `printed_and_sent`, `printed_and_added_to_db`, `printed_and_invalid_kid`, `not_printed_and_sent`, `not_printed_and_added_to_db` — and the field "appears only when the document was to be sent as an eDocument". | P | `SPEC` `schemas/definitions-e_document_obj` (`dist.json:5376`) |
| P24 | `jpkid` is defined as, and only as, "the document's JPKID number". | P | `SPEC` `request_obj.properties.jpkid` (`dist.json:5438`) |
| P25 | GET 404 = no request with that id; GET 500 = internal NoviAPI server error (example code 13). | P | `SPEC` `paths.…get.responses`; `schemas/not_found`, `schemas/internal_server_error` |
| F5 | **The device block is readable off any request id**, including long-finished ones, with no submission of your own: `device.status=ERROR`, `error.code=1`, `"No paper"`. | F | `ADR:67` |
| F6 | The first check after a submit catches paper-out in **64 ms**, carrying the printer's own description. | F | `ADR:68` |
| F7 | One long-poll response is not guaranteed to reach a terminal state; `QUEUED` or `PENDING` after one check is not failure. | F | `LIBHW` `docs/hardware-testing.md:92-94, 155-157` |
| F8 | On POINT 1.00 a confirmed `nf_printout` reaches `DONE` with `request.error is None` and `device.status == "OK"`; a `status_send`/`confirm`/`check` round trip returns a populated `request.response.status.device`. | F | `LIBHW` `tests/hardware/test_nf_printout.py:32-45`; `tests/hardware/test_status_flow.py:36-41` |
| F9 | Non-fiscal jobs are invisible to `receipt_check`. | F | `CONS` `noviapi.py:296` |

### Cancel

| # | Fact | Cat | Source |
| --- | --- | --- | --- |
| P26 | **Deletion is permitted only while the status is `STORED` or `QUEUED`**: "There may be a need to delete a sent request so that it is not executed. Deletion is possible only when the command is in the queue and its status is `STORED` or `QUEUED`." Stated identically on all 11 resources. | P | `SPEC` `paths./api/v1/receipt/{id}.delete.description` (`dist.json:625`) and copies (`897, 1146, 1413, 1671, 1941, 2208, 2475, 2736, 2982`, plus `/lock/{id}`) |
| P27 | DELETE 200 answers `{"request":{"status":"DELETED"}}`. **`DELETED` is not a member of the lifecycle enum either.** | P | `SPEC` `components/responses/200_deleted` → `schemas/deleted` (`enum == ["DELETED"]`); `examples/deleted` |
| P28 | DELETE 400 means "the request is in a mode that does not allow deletion; the request is being processed or has finished". | P | `SPEC` `components/responses/400_deletion_not_allowed.description` (`dist.json:12585`) |
| P29 | The 400 body is `{"exception":{"code":9,"description":"Deletion not allowed."}}` — note the **trailing period**, which is in the `enum` as well as the example. | P | `SPEC` `schemas/deletion_not_allowed` (`dist.json:11424`); `examples/deletion_not_allowed` |
| F10 | **DELETE on a confirmed request answered `400 {"code":9,"description":"Deletion not allowed"}` — and it printed anyway, 15 minutes later.** | F | `ADR:71` |
| F11 | DELETE on a `STORED` request answered `200 {"request":{"status":"DELETED"}}`, then `404`, and the queue counter decremented. | F | `ADR:72` |
| F12 | The same on a real fiscal `/receipt`: `200 DELETED`, `404`, queue clean, nothing printed, no fiscal document. | F | `ADR:73` |

### The queue, and what destroys requests

| # | Fact | Cat | Source |
| --- | --- | --- | --- |
| P30 | `GET /api/v1/queue` returns `requests_in_queue` = "the number of **unprocessed** requests in the NoviApi queue". | P | `SPEC` `schemas/get.properties.requests_in_queue` (`dist.json:3051`) |
| P31 | `DELETE /api/v1/queue` removes only the **unconfirmed** requests — the 200 gloss is "Correctly deleted the unconfirmed requests from the queue", though the summary and schema say only "Clearing the NoviApi queue". | P | `SPEC` `paths./api/v1/queue.delete.responses.200.description` (`dist.json:189`); `schemas/delete` |
| P32 | **Fiscalisation or a RAM reset erases the entire queue**, and "it will no longer be possible to check their status". | P | `SPEC` `info.description` |
| P33 | A daily report erases queue entries recorded **before the previous report**. If unconfirmed commands are queued when a daily report runs, the printer warns, but the report can be forced and the unconfirmed commands are deleted. | P | `SPEC` `info.description` |
| P34 | A daily report issued as a NOVITUS or XML packet deletes unconfirmed queue commands **automatically**, with no warning. | P | `SPEC` `tags.9.description` (`dist.json:61`) |
| P35 | `POST /api/v1/daily_report` answers **409 with a different meaning from every other 409**: code 10 `"Stored requests in queue"`, i.e. unconfirmed work is still queued. | P | `SPEC` `paths./api/v1/daily_report.post.responses.409` → `schemas/requests_in_queue`; `examples/requests_in_queue` |
| P36 | The queue can also be cleared out of band from the device menu ([3 SERWIS]/[3.3]/[3.3.1]/[9 ZERUJ NOVIAPI]/[1 ZERUJ KOLEJKĘ NOVIAPI]). | P | `SPEC` `info.description` |

### Token, and the concurrency envelope

| # | Fact | Cat | Source |
| --- | --- | --- | --- |
| P37 | A token is valid **20 minutes** by default. The device allows a limited number of new-token fetches per window (default **10 per hour**). Exceeding it **deletes the current token**; recovery is a device-menu unlock. | P | `SPEC` `paths./api/v1/token.get.description`; `info.description` |
| P38 | The 429 body carries `allowed_refresh_date` in UTC `yyyy-MM-ddThh:mm:ssZ`, with example code 2 `"Too many token requests"`. 429 is declared **only** on `GET /api/v1/token`. | P | `SPEC` `schemas/exception_obj`; `examples/too_many_token_requests`; `paths./api/v1/token.get.responses` |
| P39 | `PATCH /api/v1/token` refreshes and "is not treated as fetching a new token", and it accepts the last generated token **even after expiry**. | P | `SPEC` `paths./api/v1/token.patch.description` |
| P40 | 401 bodies are one of `"Token expired"`, `"Token not found"`, `"Token incorrect"` (example code 4). | P | `SPEC` `schemas/token`; `examples/token` |
| P41 | Up to 10 POS stations, one REST server per configured port (default 8888–8897), optional MAC filter per server. Changing NoviAPI configuration requires zeroed totalizers, i.e. a daily report must have been done. | P | `SPEC` `info.description` |
| P42 | Protocol requirements: UTF-8, REST, HTTP or HTTPS (HTTPS needs a certificate uploaded to the printer). | P | `SPEC` `info.description` |
| P43 | `/api/v1/lock` is supported **only on INFIS 1.30**. NoviAPI does not support ticket ("biletowe") or pharmacy receipts. | P | `SPEC` `info.description` |
| F13 | Some printer firmware **404s the bare `/api/v1` root probe even when fully configured and working** — directly contradicting P3. | F | `CONS` `noviapi.py:158-160`; corroborated by `LIBHW` `docs/hardware-testing.md:148` ("or the device rejects the API root probe") |
| F14 | The token rate limit was observed as a **~40-minute lockout** on `GET /token`. | F | `ADR:310-314` |
| F15 | Only POINT firmware 1.00 has been verified by this project; the rest of the matrix is vendor-declared compatibility. | F | `LIBHW` `docs/hardware-testing.md:33-43, 50-52` |

### Integrator policy — this library `[lib]`

| # | Fact | Cat | Source |
| --- | --- | --- | --- |
| I1 | `RequestStatus.status` is **required** and closed to the 6 literals. No check-response schema in the contract has a `required` array, so a body with no `status` is contract-legal and this library rejects it as a transport error. | I `[lib]` | `LIB` `models.py:687-688`; `client.py:141-148`; vs `SPEC` `schemas/get-2` (no `required`) |
| I2 | `CheckResponse.device` and `CheckResponse.request` are both required. | I `[lib]` | `LIB` `models.py:722-724` vs `SPEC` `schemas/get-2` (no `required`) |
| I3 | `CheckResponse` accepts a third top-level key, `exception`, which the contract's `get-2` forbids (`additionalProperties: false`). | I `[lib]` | `LIB` `models.py:725` vs `SPEC` `schemas/get-2.additionalProperties == false` |
| I4 | `DeviceStatus` enforces error presence **both ways**: `error` is required when status is `ERROR` *and forbidden when it is `OK`*. The contract implies the first half and never states the second. | I `[lib]` | `LIB` `models.py:573-579` vs `SPEC` `schemas/error_dev_obj.description` |
| I5 | One merged `RequestStatus` spans all 7 per-resource contract variants (P21). Only the `response` variant is enforced per endpoint, via `allowed_response_keys`; `id`, `jpkid`, `e_document` and `error` are accepted for every resource — including `error` on `/status`, which the contract does not define. | I `[lib]` | `LIB` `models.py:687-693`; `client.py:196-219` vs `SPEC` `get-2`…`get-8` |
| I6 | The HTTP→exception taxonomy is the library's own naming: 400 `ValidationErrorResponse`, 401 `AuthenticationError`, 403 `MultipleAccessError`, 404 `NotFoundError`, 409 `ConflictError`, 429 `TooManyTokenRequestsError`, 500 `InternalServerError`, 507 `ProtectedMemoryFullError`. | I `[lib]` | `LIB` `client.py:174-193`; `exceptions.py:27-56` |
| I7 | `MultipleAccessError` subclasses `AuthenticationError` — a reading of P13's "the token has been deleted", not a contract statement. It also collapses 409's two contradictory meanings (P14 vs P35) into one `ConflictError`. | I `[lib]` | `LIB` `exceptions.py:35-36`; `client.py:182-183` |
| I8 | On 401 the client refreshes the token once and retries the request; on any `AuthenticationError`/`MultipleAccessError` it clears the cached token. The contract prescribes no retry. | I `[lib]` | `LIB` `client.py:455-466` (async twin at `547-558`) |
| I9 | Long-poll arithmetic: the HTTP read timeout is widened to `timeout_ms/1000 + 5 s`. | I `[lib]` | `LIB` `client.py:65, 107-123` |
| I10 | `poll_hardware_request` treats `{DONE, ERROR}` as terminal and `{QUEUED, PENDING}` as retryable — so **`STORED` and `UNKNOWN` are in neither set** and end the loop on the first response. | I `[lib]` | `LIB` `_hardware_polling.py:7-8, 30-33` |
| I11 | Hardware-test safety envelope: `--run-hardware` / `--run-hardware-stateful` opt-in, xdist refused, and receipt/invoice/daily_report/lock/configuration hardware tests out of bounds. | I `[lib]` | `LIBHW` `docs/hardware-testing.md:65-74, 101-103, 163-169` |

### Integrator policy — the consumer app `[cons]`

Listed because map #1 puts verdict collapsing out of scope; this is the material
that must **not** migrate into the thin layer.

| # | Fact | Cat | Source |
| --- | --- | --- | --- |
| I12 | **`UNKNOWN` polls as `PENDING`**, because "the printer has no record of this request" is not proof that nothing was fiscalized "and must never trigger a reprint by itself". | I `[cons]` | `CONS` `noviapi.py:605-607, 632-633` |
| I13 | `STORED`, `QUEUED`, `PENDING`, `UNKNOWN` all collapse to one `PENDING` verdict. | I `[cons]` | `CONS` `noviapi.py:632-633` |
| I14 | `device.status == "ERROR"` is tested **first** and short-circuits every request state, so `DONE` on an errored device reports `FAILED`. | I `[cons]` | `CONS` `noviapi.py:625-629` |
| I15 | `DONE` with `request.error is None` → `SUCCEEDED`; `DONE` *with* an error → `FAILED`. | I `[cons]` | `CONS` `noviapi.py:636-640` |
| I16 | The close gate reads the device block alone, "deliberately blind to the request: a stored request against a healthy printer is ready to confirm whatever its own status happens to be". | I `[cons]` | `CONS` `noviapi.py:580-586` |
| I17 | A printer that cannot be reached is reported unwell: "a device that did not answer is not a device that said it was fine". | I `[cons]` | `CONS` `noviapi.py:206-211` |
| I18 | A DELETE refusal is surfaced as `refused_by_printer: True` (a printer verdict); a transport error as `False` (an unknown). | I `[cons]` | `CONS` `noviapi.py:247-253, 262-270` |
| I19 | A 404 on the root probe falls back to `queue_check()` rather than declaring the printer down — policy built on F13. | I `[cons]` | `CONS` `noviapi.py:157-161` |
| I20 | Rollback is permitted **only** where the system knows no paper exists: a rejected send, or a device error on a still-`STORED` request. Once confirm is accepted the sale commits, "whatever the confirmation poll later says". | I `[cons]` | `ADR:178-183` |
| I21 | The close sequence: all writes atomic → send (`STORED`) → read `device.status` → delete-and-roll-back or commit → confirm → poll outside every lock. | I `[cons]` | `ADR:159-176` |
| I22 | One shared token per Edge node across processes, refreshed proactively — policy built on P13 and P37. | I `[cons]` | `CONS` `noviapi.py:41-44` |

## The state transition graph, as the contract sanctions it

Solid edges are stated by `SPEC`. Everything else is absent from it.

```mermaid
stateDiagram-v2
    [*] --> STORED: POST 201 (P5, P6)
    STORED --> [*]: DELETE 200 DELETED (P26, P27)
    QUEUED --> [*]: DELETE 200 DELETED (P26)

    state "deletable — \"in the queue\"" as Deletable {
        STORED
        QUEUED
    }
    state "not deletable — \"being processed or finished\" (P28)" as Locked {
        PENDING
        DONE
        ERROR
    }
    state "UNKNOWN — unclassified" as UNKNOWN

    Deletable --> Locked: ??? no stated edge
    Locked --> [*]: queue destroyed by fiscalisation / RAM reset / daily report (P32, P33, P34)
```

What that diagram is really saying:

1. **One transition is stated: nothing → `STORED`, by POST 201.** It is the only
   edge in the contract with both endpoints named.
2. **`PUT` confirm has no stated destination state.** The contract says the
   printer then executes the command (P11) and that the reply carries
   `CONFIRMED` (P12) — but `CONFIRMED` is not in the lifecycle enum, so the
   contract never says which of `QUEUED`/`PENDING`/`DONE` a confirmed request is
   in. `CONFIRMED` and `DELETED` are **reply vocabulary, not states**; the
   protocol has three disjoint status alphabets, and only one of them is a
   lifecycle.
3. **The DELETE rule is the only thing that partitions the enum.** P26 and P28
   together split it into `{STORED, QUEUED}` = "in the queue, revocable" and
   `{PENDING, DONE, ERROR}` = "being processed or finished, irrevocable". This is
   the strongest lifecycle statement in the whole document, and it arrives as a
   side effect of documenting an error response.
4. **`UNKNOWN` is in neither partition.** The contract never says whether DELETE
   on an `UNKNOWN` request answers 200, 400, or 404.
5. **No state is declared terminal**, and no edge between two lifecycle states is
   stated anywhere in the document.
6. The only sanctioned exit from an irrevocable state is **queue destruction**
   (P32–P34) — and the contract does not say what a later GET on such an id
   returns.

## What the contract is silent about

1. **What `QUEUED`, `PENDING`, `DONE`, `ERROR` and `UNKNOWN` mean.** The `status`
   field's entire documentation is one of two boilerplate sentences. For
   `receipt`/`invoice`/`nf_printout`/`lock`/`daily_report` it is "Information
   about the command's status in the NoviApi database"; for
   `eft`/`graphic`/`configuration`/`status`/`direct_io` the six-value enum is
   glossed **"Information that the command has been put into the database"** —
   the `STORED` gloss copy-pasted onto the whole lifecycle. Evidence that the
   glosses are boilerplate rather than semantics.
   (`SPEC` `schemas/get-4…get-8.definitions.request_obj.properties.status.description`.)
2. **`UNKNOWN` is never mentioned in prose at all** — it exists only as the sixth
   element of eight identical enum arrays. Nothing says whether it means "never
   heard of it", "forgotten", "cannot tell", or "wiped by a daily report".
3. **Which state a confirmed request enters** (see graph note 2).
4. **Whether any state is terminal**, and whether a state can be re-entered.
5. **Any edge between two lifecycle states.** The transition graph does not exist
   in the document.
6. **Whether `status` is even present.** No check-response schema declares a
   `required` array; `additionalProperties: false` closes the object without
   making anything mandatory.
7. **What happens to an accepted job the device cannot finish.** No stalled
   state, no timeout, no expiry, no retry contract. F3 (indefinite `PENDING`) has
   no home in the contract.
8. **Whether a refused DELETE leaves the job to print.** P28 says the request is
   "being processed or has finished" and stops there. F10 is the consequence, and
   it is nowhere promised or denied.
9. **Whether anything printed.** `e_document.status` (P23) exists only for
   eDocuments; `jpkid` (P24) is defined as a number and nothing else. For an
   ordinary paper receipt the contract offers no field that answers "is it on
   paper".
10. **The numeric error-code registry.** Every `code` in the document is typed
    `integer` with the description "Error code". The values 1, 2, 4, 6, 7, 8, 9,
    10, 11, 13, 14 appear **only in non-normative `examples`**; 3, 5 and 12 are
    absent entirely. **Device** error codes (`error_dev_obj`) are not enumerated
    anywhere — the observed `device.error.code == 1` / `"No paper"` (F5) has no
    contract entry, and it collides numerically with exception code 1
    `"Not found"`. Two code spaces, one field name, no statement that they are
    separate registries.
11. **Idempotency.** Nothing about re-sending the same payload, re-confirming an
    already-confirmed id, or DELETE-ing twice.
12. **Concurrency beyond P13.** One confirm at a time per server is stated;
    whether concurrent GET or POST from another station is safe is not.
13. **Whether request ids are ever reused**, and how long a finished request stays
    checkable (beyond the queue-destruction rules P32–P34).
14. **Which states the queue counter counts.** P30 says "unprocessed" and P31 says
    "unconfirmed" — two different words for two operations on the same queue, and
    neither is mapped onto the enum.
15. **Any latency promise.** No response-time guarantee, which is what makes the
    long-poll `timeout` (P16) the only flow-control tool available.
16. **`ERROR` on a status read has nowhere to live.** `get-7`
    (`/api/v1/status/{id}`) admits `{status, id, response}` and no `error`
    property, yet its `status` enum still includes `ERROR` (P21). An internally
    inconsistent schema.

## Where contract and hardware disagree

**D1 — The root probe. A flat contradiction.** P3 says `/api/v1` GET answers 200
when communication is correct. F13: firmware exists that 404s it while fully
configured and working. Both this library's own docs
(`docs/hardware-testing.md:148`) and the consumer (`noviapi.py:158-160`) already
carry the workaround. The contract does not admit the case.

**D2 — `"Deletion not allowed"` vs `"Deletion not allowed."`** The contract puts
a trailing period in both the `enum` and the example (P29, `dist.json:11424`);
the device answered without one (F10, `ADR:71`). Any client that matches on the
description string breaks. This library does not — it dispatches on status code
(I6) — but the `enum` is a wire promise the device does not keep.

**D3 — What a refused DELETE means.** The contract frames DELETE as the way to
stop a request "so that it is not executed" (P26) and 400 as "being processed or
has finished" (P28). A reasonable integrator reads that as *too late, it already
ran*. On hardware the job had **not** run — there was no paper — and it printed
15 minutes later (F10). "Being processed" is a state a job can occupy
indefinitely, and the refusal is final in fact while the contract never says so.
Not a contradiction in letter; a contradiction in what the letter invites you to
believe.

**D4 — Confirmation as safety.** The contract presents the two-phase handshake as
the mechanism that delivers "security and certainty of executed transactions"
(P11) — which reads as though confirmation *ends* the uncertainty. F1, F3 and F10
together say the opposite: confirmation is precisely where uncertainty begins,
because from that instant the job is irrevocable and may be unfinishable for an
unbounded time. The contract never acknowledges the interval between "confirmed"
and "printed".

**D5 — Two clients of this library disagree about `UNKNOWN`, and neither can cite
the contract.** `poll_hardware_request` stops polling on `UNKNOWN` (I10); the
consumer keeps polling it as `PENDING` (I12). Because of silence 2, both are
guesses. This is the single clearest demonstration that the map's Destination is
needed: two callers of one library reached opposite conclusions about the same
enum member, and the library gave neither of them anything to read.

## Consequences for the thin layer

Feeds map #1's tickets #4 (where protocol truth is written down), #5 (which
derived accessors the thin layer exposes) and #6 (a protocol-faithful test
double).

- Only P- and F-rows may become this library's documented truth, and every F-row
  must carry its provenance — **one unidentified device** for the `ADR` rows,
  POINT 1.00 for the `LIBHW` rows.
- The safest derived accessors are the ones the contract actually sanctions:
  *revocable* (`status in {STORED, QUEUED}`, P26) and *refused-by-the-queue-rule*
  (`status in {PENDING, DONE, ERROR}`, P28). Both are pure restatements of one
  contract sentence, and neither claims anything about paper.
- Any accessor that answers "did it print" would be an opinion, not a fact: the
  contract has no such field outside eDocuments (silence 9), and the hardware
  says `DONE` and paper are not the same event (F3, F4, F10).
- `UNKNOWN` cannot be given a meaning by this library. It can only be documented
  as *the protocol defines no meaning for this value* (silence 2), with D5 as the
  reason that sentence has to exist.
- I1–I5 are places where the models are already **stricter or looser** than the
  contract. They are defensible, but they are undocumented decisions, and #4
  should decide whether they are promises.
- A protocol-faithful test double (#6) can only be built from the P-rows, and the
  graph above shows how little that is: one stated transition, one stated
  partition, and no stated terminal state. The double will have to make the same
  guesses the contract forced on the consumer — which is itself an argument for
  writing them down as this library's declared behaviour rather than leaving them
  implicit.
