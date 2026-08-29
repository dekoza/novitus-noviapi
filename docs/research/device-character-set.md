# What character set the device accepts, and whether the protocol says so

Research asset for [minder/novitus-noviapi#3](http://192.168.129.37:30008/minder/novitus-noviapi/issues/3),
under map [#1](http://192.168.129.37:30008/minder/novitus-noviapi/issues/1).
Written 2026-08-01. Every claim below is sourced; anything unsourced is marked
**untested**.

Scope note from the parent map: transliteration is out of scope. This asset asks
only what can be *validated*, never what should be *rewritten*.

## Summary

The protocol states an **encoding** for the transport (UTF-8) and says nothing
whatsoever about a **printable character repertoire**. Not one of the 91 `pattern`
constraints in the vendor spec sits on a free-text field. The consumer app's
ASCII fold is not backed by any recorded device observation — the one hard
technical constraint its own comments cite belongs to reportlab, not to the
printer — and that same app already sends *unfolded* Polish article names to a
real device on every receipt without a recorded complaint. On current evidence
there is no character rule this library can honestly validate.

## 1. What the vendor spec says

The vendored snapshot is the vendor's own published document and it is **current**:
`contracts/openapi/manifest.json` records `source_url`
`https://noviapi.novitus.pl/dist.json` and sha256
`9515778196aba002d67a20e9658c4a52e4c5b0346b35d2c1f4aa979c5cccfe00`; re-fetching
that URL on 2026-08-01 returned 479 932 bytes hashing to exactly that digest.
Spec version `1.0.4` (`info.version`), latest changelog entry `1.0.4 (10.02.2026)`.
So the findings below are not stale-snapshot artefacts.

### The only two encoding statements in the whole document

**(a) UTF-8, for the transport.** `contracts/openapi/dist.json` line 5
(`info.description`), in the `## Ograniczenia` ("Limitations") section:

> Wymagania techniczne:
>   * Kodowanie UTF-8,
>   * REST API,
>   * Protokoły HTTP i HTTPS.

"Technical requirements: UTF-8 encoding, REST API, HTTP and HTTPS protocols."
This is a statement about how the request is encoded, not about which glyphs the
print head can form. It is the *only* charset-shaped rule the protocol imposes on
normal requests.

**(b) Windows-1250, for Direct IO XML only.** `contracts/openapi/dist.json`
line 81, the `Direct IO` tag description:

> Direct IO pozwala na przesłanie dowolnego rozkazu z protokołów komunikacyjnych
> NOVITUS lub XML. Dla rozkazu protokołu XML wymagane jest, aby pakiet przesyłany
> był w stronie kodowej Windows-1250.

"For an XML-protocol command the transmitted packet must be in the Windows-1250
code page." This is the one place the vendor names a code page — and it is scoped
to the raw escape-hatch endpoint, where the caller hands over a base64 blob
(`xml_cmd.base64`, pattern `^(?:[A-Za-z0-9+/]{4})*...$`, line-cited in §2). It
says nothing about the JSON receipt/invoice/printout endpoints. Notably it is
*evidence against* assuming ASCII: Windows-1250 is a Central-European code page
that **does** contain ł, ą, ę, ż, ź, ć, ń, ó, ś. If anything, the only code page
the vendor ever names is one that carries the full Polish alphabet.

### There is no third statement

Searching the entire 479 KB document for `charset`, `character set`, `code page` /
`strona kodowa`, `kodowanie`, `dozwolone znaki` ("allowed characters"),
`dopuszczalne znaki`, `polskie znaki` ("Polish characters"), `diakrytyczne`
("diacritic"), `Mazovia`, `Latin-2`, `ISO-8859`, `CP852` returns only the two hits
above. `Mazovia`, `Latin-2`, `ISO-8859` and `CP852` — the code pages older Novitus
serial protocols are associated with — do not appear at all.

Every one of the 21 occurrences of the string `ASCII` in the spec is the name of
the decorative `ascii_art` line type, e.g. `dist.json` line 3856:

> "Linia ASCII ART wydruku niefiskalnego. Linia ASCII ART możliwa do wykonania
> wyłącznie dla drukarki POINT."

("ASCII ART line of a non-fiscal printout. Possible only on the POINT printer.")
That is a *print mode*, not a charset declaration. Nothing in the spec claims
printed text is ASCII.

### No `pattern` guards any free-text field

The spec carries 91 `pattern` constraints. Enumerated exhaustively, they fall into
exactly three families, and **none** is a character-repertoire rule on printed text:

| Family | Pattern | Example fields |
| --- | --- | --- |
| Decimal amounts | `^\d{0,9}(\.\d{0,2})?$`, `…{0,4}`, `…{0,6}` | `article_obj.price`, `article_obj.quantity`, `summary_obj.total`, `advance_obj.value`, `eft_obj.vat` |
| Dates | `([0-9]{2})([:/\-.]{1})([0-9]{2})…` and `([0-9]{4})-([0-9]{2})-…Z$` | `info_obj.date_of_sell`, `daily_report.date`, `token-2.expiration_date` |
| Base64 blobs | `^(?:[A-Za-z0-9+/]{4})*(?:[A-Za-z0-9+/]{2}==\|[A-Za-z0-9+/]{3}=)?$` | `graphic.base64`, `nov_cmd.base64`, `xml_cmd.base64`, `packet_obj.value` |

Every printed-text field is constrained by **length alone**:

| Field | Schema location | Constraints |
| --- | --- | --- |
| `textline.text` | `textline_obj.properties.text` | `minLength 1`, `maxLength 64`, no pattern |
| `ascii_art.text` | `ascii_art_obj.properties.text` (`dist.json` L3856 ff.) | `minLength 1`, `maxLength 64`, no pattern |
| `barcode.text` | `barcode_obj.properties.text` | `minLength 1`, `maxLength 52`, no pattern |
| `qrcode.text` | `qrcode_obj.properties.text` | `minLength 1`, `maxLength 1852`, no pattern |
| `Article.name` | `article_obj.properties.name` (`dist.json` L3262) | `minLength 1`, `maxLength 60`, no pattern |
| `Article.description` | `article_obj.properties.description` | `minLength 1`, `maxLength 177`, no pattern |
| `Advance.description` | `advance_obj.properties.description` | `minLength 1`, `maxLength 60`, no pattern |
| `info_obj.number` (invoice) | `info_obj.properties.number` | `minLength 1`, `maxLength 56`, no pattern |
| `info_obj.payment_form` / `paid` | `info_obj.properties.*` | `maxLength 20` / `29`, no pattern |
| `buyer_obj.nip` | `buyer_obj.properties.nip` | `minLength 1`, `maxLength 16`, no pattern (not even a NIP format) |
| `system_info_obj.cashier_name` | `system_info_obj.properties.cashier_name` | `minLength 1`, `maxLength 32`, no pattern |

The contract's answer to the ticket's question 1 is therefore unambiguous: **the
contract does not constrain characters at all.** Where the vendor wanted a
character-level rule it wrote a `pattern` — 91 times. It never wrote one on text.

### Two adjacent spec statements that matter for interpretation

**The fiscal-name derivation.** `dist.json` line 3262, `article_obj.name`:

> Nazwa towaru ma szczególne własności, podczas sprzedaży. Drukarka fiskalna
> dokonuje wyznaczenia nazwy fiskalnej która to **ignoruje wielkości liter oraz
> spacje i większość znaków specjalnych**. […] Pomimo wyznaczenia nazwy fiskalnej
> na paragonie jest drukowana „Nazwa towaru/usługi”

"The fiscal printer derives a *fiscal name* which ignores letter case, spaces and
**most special characters**. […] Despite the fiscal-name derivation, the receipt
prints the [given] product name." This is the closest the protocol comes to
discussing characters, and it is decisive in two ways:

1. It confirms the device prints the name **as supplied** — the derivation affects
   only the internal identity used for the tax-step rule (`zasada schodka
   podatkowego`).
2. It is *unspecifiable*. "Most special characters" names no set, and the vendor
   deliberately left it vague because the mapping is firmware-internal. A library
   cannot validate against "most".

It also carries a real warning for anyone tempted to fold text on the caller's
behalf: since the fiscal name is derived from the characters sent, changing
`Bułka` to `Bulka` may or may not change the derived fiscal identity, and hence
which PTU rate the tax-step rule binds. That is a fiscal-consequence argument for
keeping transliteration out of this library, independent of the map's scoping
decision.

**The device's failure mode for over-long barcode input** — the one place the spec
describes what happens on bad input to a text field. `barcode_obj.properties.text`:

> Uwaga! Wysyłając większą niż dopuszczalna ilość znaków, kod nie zostanie
> wydrukowany.

"Warning! If you send more characters than allowed, the code will not be printed."
Silent omission, not an error. So the protocol's documented posture on unprintable
text-field content is *the device drops it quietly* — which is precisely why a
caller cannot learn a charset rule by observing return codes.

### The protocol cannot even report a character error

`error_obj` / `error_dev_obj` / `definitions-error_obj` are open shapes —
`{code: integer, description: string}` with no `enum` on either field. The only
enumerated `description` values anywhere are `"Too many token requests"`
(`exception_obj`) and `"Internal server error"` (`internal_server_error`). There is
no defined "invalid character" code to detect, and no vendor list of error codes in
the document to map one against.

## 2. What this library currently does

`src/noviapi/models.py` matches the spec exactly: only **two** pattern-bearing
string types exist, and both are non-text.

- L15–19: `BASE64_PATTERN` and `REQUEST_DATE_PATTERN` — the only two patterns in
  all of `src/` (`grep -rn pattern src/` returns exactly lines 28 and 30).
- L26–29 `Base64String`: `StringConstraints(min_length=1, max_length=100000, pattern=BASE64_PATTERN)`.
- L30 `RequestDate`: `StringConstraints(pattern=REQUEST_DATE_PATTERN)`.

Every printed-text field is length-only, with no pattern and no charset:

| Model field | Line | Constraint |
| --- | --- | --- |
| `TextLine.text` | L268 | `StringConstraints(min_length=1, max_length=64)` |
| `Barcode.text` | L273 | `StringConstraints(min_length=1, max_length=52)` |
| `QRCode.text` | L278 | `StringConstraints(min_length=1, max_length=1852)` |
| `AsciiArtLine.text` | L299 | `StringConstraints(min_length=1, max_length=64)` |
| `Article.name` | L68 | `StringConstraints(min_length=1, max_length=60)` |
| `Article.description` | L76–82 | `StringConstraints(min_length=1, max_length=177)` |
| `Advance.description` | L92 | `StringConstraints(min_length=1, max_length=60)` |
| `Discount.name` | L58 | `max_length=20` |
| `ArticleCode.value` | L64 | `max_length=191` |
| `Container.name` | L98 | `max_length=60` |
| `NamedPayment.name` | L109 | `max_length=24` |
| `EDocument.transaction_id` | L129 | `max_length=100` |

There is no charset, encoding, diacritic or transliteration handling anywhere in
`src/` — a case-insensitive grep for `charset|encod|ascii|diacrit|unicode|utf|1250|latin|codepage|transliter|fold` over `src/`
returns only `token_store.py:136` (`base_url.encode()` for a cache-key hash) and
the `AsciiArtLine` / `ascii_art` identifiers. The library holds no opinion about
characters today, and states none.

**The library is already compliant with the one rule the protocol does state.**
Payloads go out through httpx `json=` (`src/noviapi/client.py` L480 and L572,
sync and async). With httpx ≥ 0.28 — the floor pinned in `pyproject.toml` L28
(`"httpx>=0.28,<1.0"`) — `json=` serialises with `ensure_ascii=False` and encodes
UTF-8, verified against the installed httpx 0.28.1: `{"text": "Zażółć"}` produces
the bytes `b'{"text":"Za\xc5\xbc\xc3\xb3\xc5\x82\xc4\x87"}'`, i.e. raw UTF-8, not
`\uXXXX` escapes. So non-ASCII text reaches the device exactly as
`## Ograniczenia` requires. Nothing needs fixing here; it is worth documenting as
the reason the library needs no encoding knob.

The contract test does not touch this either way: `tests/contract/test_openapi_contract.py`
asserts only that the snapshot is valid JSON with an `openapi` `3.x` version and
title `NoviApi` (L42–46), that `REQUIRED_PATHS` are present (L49–52), and that the
manifest's sha256 and version match the snapshot (L55–62). It does **not** compare
per-field constraints, so adding a pattern to a text type would not be caught as a
contract divergence by the current suite — a reason to be more careful, not less.

## 3. What real hardware has actually shown

**Nothing about non-ASCII.** This is a documented gap, not an inference.

`docs/hardware-testing.md` describes the whole hardware suite (L76–103). The only
test that puts text on paper is the non-fiscal printout, and its payload is
`Greetings from the test suite!` (L88, L132) — pure ASCII. Confirmed in the source:
`tests/hardware/test_nf_printout.py` L19–20 sets
`textline=TextLine(text='Greetings from the test suite!')`, and all four files in
`tests/hardware/` contain **no non-ASCII byte at all** (verified with
`grep -P '[^\x00-\x7F]'`).

The device coverage that does exist is narrow and unrelated: `POINT` firmware
`1.00` is the only project-verified combination (`docs/hardware-testing.md` L45–52,
"manual project verification"), with the wider matrix being vendor-declared only
(L20–43).

No document in this repo discusses characters at all: a repo-wide grep over
`*.md`, `*.py`, `*.toml`, `*.yaml`, `*.yml` for
`charset|character set|code page|diacrit|diakryt|transliterat|unidecode|NFKD|fold_to_ascii|windows-1250|iso-8859|cp852|mazovia`
returns **zero** hits outside the vendored `dist.json`.

**Status: untested.** What a Novitus device does with `ł` in a `textline.text` is,
as of today, unknown to this project. Nobody has sent one.

## 4. Was the consumer's fold driven by evidence?

The consumer is `nukem2_again` (a different repo; read-only for this work).
`apps/fiscal_orchestration/printout.py` L32–45:

```python
def fold_to_ascii(text: str) -> str:
    """Fold to ASCII, preserving letters rather than dropping them.

    A plain `encode("ascii", "ignore")` would turn "Zażółć" into "Zac" — the
    receipt names a real buyer, so mangling it is worse than transliterating.
    The receipt vocabulary is already written this way ("Rownowartosc").

    Public because printed paper other than the fiscal receipt needs the same
    fold: the Protokół wymiany (#223 / W8) renders through reportlab's builtin
    Helvetica, whose WinAnsi encoding has no Polish diacritics, and it is
    handed to the customer alongside the paragon — the two must read alike.
    """
    decomposed = unicodedata.normalize("NFKD", text.translate(_MANUAL_FOLDS))
    return decomposed.encode("ascii", "ignore").decode("ascii")
```

with L21–29 above it:

```python
# Novitus text lines are 64 ASCII characters wide. Both limits are enforced
# here at payload build — the noviapi driver applies neither (#118).
_MAX_TEXTLINE = 64

# NFKD decomposes most Polish diacritics into letter + combining mark, which
# the ASCII encode below then strips back to the base letter. Ł/ł are the
# exception — they have no decomposition, so folding them is explicit or the
# letter would vanish entirely.
_MANUAL_FOLDS = str.maketrans({"ł": "l", "Ł": "L"})
```

and the fold applied before truncation at L48–51, L189, L259.

**Read the stated rationale carefully: not one clause of it is about the fiscal
printer.** Three reasons are given, and they are:

1. *House vocabulary* — "The receipt vocabulary is already written this way
   (`Rownowartosc`)". A pre-existing spelling convention.
2. *Legibility over mangling* — folding beats `encode("ascii", "ignore")`, which
   is an argument about **which** fold to use, presupposing that folding happens.
3. *reportlab* — "reportlab's builtin Helvetica, whose WinAnsi encoding has no
   Polish diacritics". This is the only hard technical constraint named anywhere in
   the comment, and **it belongs to the PDF renderer, not the printer.**

The assertion "Novitus text lines are 64 **ASCII** characters wide" (L21) is the
sole device claim, and it is unsourced. The spec says 64 *characters*
(`textline_obj.properties.text`, `maxLength 64`) and never says ASCII. (The rest of
that comment — "the noviapi driver applies neither" — is also stale today; map #1
already records it as the consumer's to fix, since `TextLine.text` does carry
`max_length=64`.)

Git history confirms the direction of causation, and shows the belief's whole
citation chain. The claim's **origin** is a parenthetical in a commit message —
**2a66d780**, `feat(pos): reframe currency from broken tender mode to receipt-display info`:

> The fiscal receipt payload (noviapi TextLine, ASCII-only, <=64 chars) prints the
> converted amount + implied rate as an extra line when set.

The code that commit added (`services._display_currency_printout_line`) carries no
comment justifying ASCII; it simply wrote the already-de-diacriticised literal
`Rownowartosc:` and `text[:64]`. From there the assumption hardened. The fold
itself entered as `printout._to_ascii` in **a2054b3b** (2026-07-20,
`feat(fiscal): printout_lines on the order receipt payload (#118)`), whose message
asserts without citation:

> The 64-char and ASCII caps are enforced here at payload build — the noviapi
> driver applies neither. ASCII folding transliterates rather than drops, so a
> Polish name survives as a name

and whose accompanying test docstring restates the assumption as fact —
`tests/unit/test_fiscal_printout_lines.py` L75,
`"""#118: the printer takes ASCII; fold rather than drop the letters."""` — a test
whose assertion only exercises `fold_to_ascii`'s own output, not the device's.
It then propagated into a spec (`docs/specs/2026-07-allegro-crossborder-receipts-implementation.md`
L52, "`Rownowartosc: {amount} {code} (kurs {rate})` (ASCII, `[:64]`)", stated as a
given) and into an unrelated module (`apps/reservations/slips.py` L223, "Email is
not ASCII-limited like the printer"). **Every one of these cites another of these;
none cites a device.** `#93`, referenced in the module docstring L4–7, required the
cross-border `Rownowartosc:` line to be *byte-identical across two builders* — a
consistency requirement between code paths, not a device finding (confirmed against
its spec record, `docs/specs/2026-07-allegro-crossborder-receipts-implementation.md`
L14, which says nothing about charset).

The fold was later made public in **067e2ee4** (2026-07-27, `feat(pos): render the
Protokół wymiany (#223)`) explicitly for reportlab: "reportlab's builtin Helvetica
encodes WinAnsi, which has no Polish diacritics". And **6be4ffdf** (2026-07-30,
`feat(catalog): the labelling pass, as services`) records the only *observed*
mojibake in the whole history — again on PDF, not paper from the printer:

> Titles now go through fold_to_ascii; reportlab's builtin Helvetica is
> WinAnsi-encoded and has no ł, ą or ę, so every Polish title has been reaching
> the sticker as mojibake.

**Verdict: the fold is convention plus caution, with a genuine but unrelated
reportlab constraint doing the arguing.** There is no recorded observation of any
Novitus device receiving a diacritic.

A full sweep of the consumer repo confirms the negative: `docs/adr/` (all 26 ADRs),
`docs/specs/`, `docs/reference/`, `docs/research/`, `docs/runbooks/`,
`docs/testing/`, `docs/meta/`, `docs/archive/`, `_specs/`, `_docs/`, every root
`*.md`, all of `apps/` and `tests/`, plus `git log --all` on the charset terms.
No receipt photo, session log, probe note or ops record about non-ASCII text exists
anywhere. `ADR-0025` — the one document that *does* carry measured device behaviour,
and says so explicitly at L59–71 ("The decision turns on how the Novitus device
behaves, so it was measured on real hardware […] Every row below is observed, not
inferred") — has eight observed rows covering paper-out, parked jobs, `DELETE` on
confirmed vs stored requests and one real fiscal `/receipt`. **Not one row concerns
characters, encoding or text rendering.** Even the consumer's own on-hardware test
print is ASCII: `apps/edge_bootstrap/services.py` L425–446
(`send_printer_test_print`) sends `"Book Nukem Edge"` and `"Wydruk testowy NoviAPI"`.
The `#93`/`#118` issue bodies live only on the Gitea instance and are not mirrored
locally, so that tracker is the sole remaining place a hardware note could hide.

### The counter-evidence nobody wrote down

The consumer does **not** actually apply its own rule to the whole payload.
`apps/fiscal_orchestration/services.py` L419–430, `build_receipt_document_payload`:

```python
    items: list[dict[str, object]] = [
        {
            "article": {
                "name": line.product_name[:60],
```

`Article.name` is truncated but **never folded**. Every receipt this bookshop has
printed therefore carries real Polish product titles — `ł`, `ą`, `ę`, `ó`, `ś`, `ż`,
`ź`, `ć`, `ń` — straight to a real device, as raw UTF-8, un-transliterated, and has
done so throughout production use. Nobody recorded the outcome, which is why this
remains **untested** in the strict sense: no one inspected the paper on purpose.

But it is strong *de facto* evidence about one specific question. If the device or
the NoviAPI server hard-rejected non-ASCII in a text field, this would be a visible
daily failure on the busiest field in the payload, not a subtle one. It effectively
rules out the "the API 4xx's on a diacritic" hypothesis — the only hypothesis that
could ever have justified a wire-level pattern. It says nothing about whether the
glyphs come out *right*, because that can only be seen on paper.

The practical consequence for this ticket is decisive: the consumer folds
`textline` text and does not fold `article.name`, both against the same device, and
has shipped both. Whatever the fold is protecting against, it is not something the
device enforces at the wire.

Worth adding: the fold is a *sound decision for the consumer regardless*. It has a
real justification (the paragon and the PDF protokół are handed over together and
must read alike) that is entirely independent of what the printer accepts. Nothing
here argues the consumer should stop folding. It argues only that its fold is not
evidence about the device, and therefore cannot be borrowed as a basis for a
library-level rule.

## 5. Is any of it expressible as a wire constraint?

Taking the three candidate rules in turn:

**Candidate A — `pattern` restricting text to ASCII.** Rejected. It would reject
input the protocol explicitly permits: the transport is UTF-8 by the vendor's own
requirement, and the only code page the vendor ever names (Windows-1250, for XML
Direct IO) *contains* the Polish alphabet. A library that 422'd on `Bułka` would be
asserting a rule no primary source states, breaking every Polish caller for a
belief traceable to one unsourced code comment in a downstream app. It would also
be unfalsifiable in the wrong direction: since the device's failure mode for bad
text-field content is documented as *silent omission*
(`barcode_obj.properties.text`), a caller could never demonstrate the constraint
was wrong from the wire.

**Candidate B — `pattern` restricting text to Windows-1250-encodable characters.**
Tempting, and the closest thing to a sourced rule, but still rejected on current
evidence. The Windows-1250 statement is scoped in the spec to "rozkaz protokołu
XML" on Direct IO, where the caller supplies base64 anyway. Generalising it to the
JSON receipt fields is an inference the document does not license — and if the
device's internal print buffer really is Windows-1250, the interesting question
(does the NoviAPI layer transcode UTF-8 into it, and what does it do with a
character that will not fit?) is exactly the untested part.

**Candidate C — reject C0/C1 control characters and lone surrogates in printed
text.** This is the one defensible sliver, and it is *not* a charset rule. It rests
on structure rather than on repertoire: `textline.text` is a single line of a
line-oriented printout, and the length limits are stated in *characters per line*
tied to paper width — `textline_obj.properties.text`: "Maksymalny rozmiar w
zależności od szerokości papieru, dla szerokości 57 mm - 44 znaki, dla szerokości
80 mm ilość znaków - 64" (the spec is internally inconsistent here: eight copies of
this sentence say `42 znaki` for 57 mm and two say `44`, which is its own small
argument that these limits are documentation-grade prose rather than a machine-
checkable rule). An embedded `\n`, `\r`, `\x00` or
`\x1b` is not a character that occupies width — `\x1b` in particular is the
protocol's own escape lead-in (`\<ESC\>` appears throughout the Direct IO framing
tables in `info.description`). Even so, the spec does not forbid them, so this
would be the library inventing a rule. **Recommendation: do not ship it as a
validator yet either** — it is the strongest candidate if any is ever wanted, and
should be decided as an explicit documented judgement in #4, not smuggled in as an
obvious length-limit sibling.

**What can be shipped now: documentation, not validation.** All three of these are
sourced, none rewrites caller text, and they are exactly the kind of truth map #1
says the thin layer owns:

- The protocol requires UTF-8 on the wire, and this library already emits it
  (`client.py` L480/L572 with `httpx>=0.28`). Callers may send Polish text; no
  encoding knob exists or is needed.
- The protocol states **no** printable character repertoire, on any text field.
  The library therefore constrains printed text by length only — deliberately, to
  match the contract.
- What a device does with a character it cannot render is **untested by this
  project**. Callers who need certainty must test their own device and firmware;
  the library will not guess on their behalf. (The consumer's ASCII fold is a
  reasonable caller-side precaution and is *not* something this library replicates.)

## 6. The answer

**On current evidence, the thin layer can validate nothing about characters — and
should not pretend otherwise.**

The protocol constrains the *encoding* of the request (UTF-8) and the *length* of
every text field. It defines no character repertoire, no code page for printed
text, and no error code for an unprintable character. Where the vendor wanted a
character-level rule it wrote a `pattern`, 91 times, and never once on a text
field. The models already mirror that exactly. Adding an ASCII pattern to
`TextLine.text`, `Article.name` or their siblings would encode a belief that no
primary source supports and that one downstream app's own comments do not actually
claim — that app's stated reason for folding is reportlab's WinAnsi Helvetica, not
the printer.

And such a pattern would break a caller that works today. The same app sends
unfolded Polish `Article.name` values to a real device on every receipt
(`services.py` L422) while folding its `textline` text — two rules, one device, both
shipped. An ASCII pattern on `Article.name` would 422 that live, working payload.
That is the strongest possible argument that this is a caller-side preference and
not a wire constraint: the wire has been carrying diacritics in production all
along.

So: keep the models as they are. Write down the three sourced facts in §5 as
protocol truth (the venue is #4's business), and label the device's behaviour
**untested** rather than guessing at it.

### The evidence that would settle it

One hardware test, on the reference device (`POINT` firmware `1.00`, per
`docs/hardware-testing.md` L41–52), added beside `tests/hardware/test_nf_printout.py`
and gated `hardware_stateful` like the existing printout test (it consumes paper):

1. Send `nf_printout_send` with a `TextLine` whose text is a Polish pangram —
   `Zażółć gęślą jaźń` — plus a second line exercising `Ł`/`ł` specifically
   (`ŁÓDŹ` / `bułka`), a third with a non-Latin script (`Привіт`, to see whether the
   device distinguishes "unmappable" from "merely accented"), and a fourth with a
   `Windows-1250`-only character that is not Polish (`ő`, `ţ`) to test whether the
   boundary is the code page or the Polish subset.
2. `nf_printout_confirm()`, then `nf_printout_check()`.
3. Record, for each line, which of four outcomes occurred:
   **(a)** HTTP-level rejection by the NoviAPI server;
   **(b)** an `ERROR` status with an `error_obj.code` — capture the code and
   description verbatim, since the spec enumerates none;
   **(c)** `DONE`, but the paper shows substituted or dropped glyphs — photograph
   the paper, this cannot be read off the API;
   **(d)** `DONE` and the diacritics print correctly.
4. Record the result in the `Project-verified hardware evidence` table of
   `docs/hardware-testing.md` against `POINT`/`1.00`.

Outcome (d) closes the question: nothing to validate, and the consumer's fold is
pure caller-side preference. Outcome (a) or (b) is the only thing that would
justify a wire constraint — and even then the constraint must be written from what
the device rejected, not from ASCII. Outcome (c) is the awkward one: it is a
rendering fact rather than a wire fact, so it belongs in documentation and in the
caller's judgement, not in a validator, since the library cannot detect it and the
device reports success.

Given the production counter-evidence in §4, **(c) or (d) is the likely result and
(a)/(b) is close to excluded already** — which means the honest framing of this test
is that its value lies in reading the *paper*, not the response. Whoever runs it
must photograph the output; a green `nf_printout_check()` would prove almost nothing
that unfolded `Article.name` has not already demonstrated in the field. If the
result is (c), the finding belongs in the caller-guidance documentation ("your
device may not render these glyphs; check yours") and the library still validates
nothing.

Note the test is worth running exactly once and writing down, because the answer is
per-firmware and this project verifies one device. Its result is evidence about
`POINT` `1.00`, not about the printer matrix.
