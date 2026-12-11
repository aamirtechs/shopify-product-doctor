# Good first issues

Seeded issues for new contributors. File each one on GitHub with
the `good first issue` and `help wanted` labels.

## 1. Add Matrixify column aliases

Title: Add Matrixify column aliases to the header map

Description: Matrixify (Excelify) product exports
use their own column names, for example `ID`,
`Command`, `Handle`, `Title`, `Variant SKU`,
`Variant Price` and `Image Src`, plus command
values such as NEW, UPDATE and DELETE. Add a
Matrixify alias set to `FIELD_HEADERS` so a
Matrixify export audits without renaming columns
first, detect the generation as `matrixify` when
its distinctive columns (`Command`, `ID`) are
present, and warn on rows whose Command is DELETE
or REPLACE, since those rows change what the rest
of the file means. Existing current and legacy
detection must not change.

Difficulty: Easy

Acceptance criteria: a Matrixify-style fixture with
Handle, Title, Command, Variant SKU and Variant
Price audits with generation `matrixify` and no
unknown-column info for the mapped columns; a
DELETE command row produces a warning naming the
handle; the clean, legacy and dirty samples report
exactly as before; README alias table and CHANGELOG
gain the new generation; tests cover the fixture
and the DELETE warning.

## 2. Add a second-file diff mode

Title: Add a diff mode comparing two product exports

Description: Add a `--diff OLD.csv` flag that
audits the main file as today and then compares it
product by product against a second export: handles
added, handles removed, and per-handle changes to
title, status, variant count, price range and
inventory total. The point is the freelancer
question "what changed between the export you sent
last week and this one" without opening both files
in a spreadsheet. Diff output goes in its own
report section and as a `diff` object in JSON; it
never changes findings or the exit code.

Difficulty: Medium

Acceptance criteria: diffing `samples/clean.csv`
against itself reports no added, removed or changed
products; a test fixture with one handle added, one
removed and one price changed reports exactly those
three; JSON gains a `diff` object only when
`--diff` is passed; README and CHANGELOG document
the flag.

## 3. Audit inventory by location columns

Title: Support inventory-by-location columns

Description: Shopify exports can carry per-location
inventory columns (for example `Inventory quantity`
plus location columns, or legacy
`Variant Inventory Qty` with a location column).
Today the tool reads one quantity column and
ignores the rest as unknown. Recognise location
quantity columns, validate each as a whole number
with the same rules as `invalid_inventory_qty`,
check that the location quantities sum to the
total quantity when both are present, and add a
per-location totals table to the report. A mismatch
between the sum and the total is a warning, since
Shopify accepts the file but stock lands in the
wrong place.

Difficulty: Medium

Acceptance criteria: a fixture with two location
columns summing to the total passes with a location
table in the report; a fixture where the sum
differs warns once per product with both numbers;
a decimal location quantity such as 4.00 errors
like the main quantity; files without location
columns report exactly as before; tests cover all
three fixtures.

## 4. Add a --fix mode for safe fixes only

Title: Add a --fix mode that writes a corrected copy for safe fixes only

Description: Add `--fix OUT.csv` that writes a
corrected copy of the input applying only fixes
that cannot change meaning: trim whitespace from
handles and SKUs, lowercase handles, rewrite
decimal inventory such as 12.00 as 12, rewrite a
comma decimal price such as 18,50 as 18.50 when
the value is unambiguous, and strip currency
symbols from prices. Every change is written to a
change log (row, column, before, after) printed
after the report and included in JSON. Anything
ambiguous (duplicate SKUs, scientific notation
barcodes, missing titles) is reported as today and
never guessed at. The original file is never
modified.

Difficulty: Medium

Acceptance criteria: running `--fix` on
`samples/sample.csv` writes a copy where 12.00
becomes 12 and 18,50 becomes 18.50, the change log
lists each edit with its row, and re-auditing the
fixed copy shows those two errors gone and no new
findings; `--fix` on `samples/clean.csv` writes an
identical catalog with an empty change log; README
and CHANGELOG document the flag and the safe-fix
list; tests cover both samples.
