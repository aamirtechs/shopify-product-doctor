# Changelog

## Unreleased

* Add `--diff OLD.csv` to compare two exports by handle.
  Text and JSON reports show additions, removals and
  changes to title, status, variant count, price range
  and inventory total. Only the current file contributes
  findings and determines the audit exit code.
* `--fix OUT.csv`: writes a corrected copy of the
  input applying only fixes that cannot change
  meaning — trim whitespace from handles and
  unambiguous (singleton) SKUs, lowercase handles, rewrite a whole-number
  decimal inventory quantity such as 12.00 as 12,
  rewrite an unambiguous comma decimal price
  such as 18,50 as 18.50, and strip currency
  symbols from prices (Price, Compare-at price
  and Cost per item). Every change is written to
  a change log (row, column, before, after)
  printed after the text report and included in
  JSON as `change_log`; with `--format csv` the
  change log goes to stderr so the CSV stays
  parseable. Ambiguous problems (duplicate SKUs,
  scientific notation, missing titles, thousands
  commas, fractional inventory) are reported as
  before and never guessed at. The original file
  is never modified; `--fix` to the input path
  itself is refused with exit code 2. On
  `samples/sample.csv`, 12.00 becomes 12 and
  18,50 becomes 18.50 with no new findings on
  re-audit; on `samples/clean.csv` the copy is
  identical with an empty change log.

## 1.0.0 - 2026-12-11

Initial release.

* Offline preflight audit of one Shopify product
  CSV, current or legacy headers, normalised
  through a current-to-legacy alias map (URL handle
  or Handle, Price or Variant Price, Barcodes or
  Barcode or Variant Barcode, Product image URL or
  Image Src, and so on). Header matching is
  case-insensitive and trims whitespace. Both a
  current and a legacy name for one field in one
  file is an error: `both_barcode_columns` for
  barcodes, `duplicate_field_columns` for the rest.
  The header generation detected (current, legacy
  or mixed) is reported, with the alias map used in
  JSON.
* Errors: blank Title on the first row for a
  handle, invalid or blank Status, invalid price
  (currency symbol, thousands comma, comma decimal,
  negative, non-numeric) for Price, Compare-at
  price and Cost per item, decimal inventory
  quantity such as 12.00, invalid inventory policy,
  duplicate option tuples, blank Option1 values and
  Default Title mixing, option name mismatches, an
  Option4 column, more than 2,048 variants, handle
  with spaces or invalid characters, missing
  handle, invalid Published, invalid weight or
  weight unit, invalid Requires shipping or
  Taxable, duplicate image position with different
  URLs, invalid image position, and one
  `smart_quotes_or_bom` error per file for a UTF-8
  BOM or curly quotes.
* Warnings: duplicate SKU, missing SKU (summarised),
  scientific notation SKU or barcode, GTIN check
  digit failures for 8, 12, 13 and 14 digit
  barcodes with gtin:, upc:, ean: and isbn:
  prefixes parsed, unusual numeric barcode length,
  duplicate barcode across products, missing
  barcode on active variants (summarised), more
  than 20 barcodes per variant, blank price, price
  with more than two decimal places, compare-at
  price at or below price, zero price on an active
  published product, cost above price, handle title
  collisions, later-row Vendor or Status mismatches,
  uppercase handle, no image, variant image not in
  the gallery (exact string match), non-https image
  URLs, missing image alt text (summarised), missing
  or over-length SEO title and description, missing
  vendor, type and tags (summarised), more than 250
  tags, more than 250 image rows, inventory set on
  an archived product, requires shipping with no
  weight, and missing Google product category on
  active products (summarised).
* Report: header block with rows, products,
  variants, image rows, header generation and
  health score (100 minus (100 times errors plus 20
  times warnings) divided by data rows, floored at
  0); status and published splits; price statistics
  and inventory totals; vendor and type tables (top
  10); price summary by vendor; coverage table for
  SKU, barcode, image, alt text, SEO title, vendor
  and tags; findings grouped by check code and
  severity with example handles; top five fix list;
  per-finding detail with row number, handle,
  message and fix hint.
* Flags: `--format text|json|csv`, `--json`,
  `--check`, `--strict`, `--fail-on
  error|warning|never`, `--active-only`,
  `--verbose`, `--max-examples`, `--out`. Exit
  codes 0 clean at the fail level, 1 findings at or
  above it, 2 file or usage error.
* Samples: `samples/clean.csv` (3 products, 7
  variants, health 100, exit 0),
  `samples/warnings-only.csv` (0 errors, 5
  warnings), `samples/legacy.csv` (legacy headers,
  0 errors, 0 warnings) and `samples/sample.csv`
  (seeded problems exercising every error code
  except `too_many_variants`, which the tests
  generate at 2,048 and 2,049 rows).
* Judgment calls: a variant row is a row with any
  variant field set or the first row for a handle,
  so image-only rows are not variants; product
  fields are read from the first row; blank
  Published means not published; a different later
  Title warns once as a collision while Vendor and
  Status mismatches warn separately; blank Price
  warns rather than errors; negative inventory is
  allowed and counted; duplicate option tuples
  compare case-insensitively while duplicate SKUs
  compare exactly; alphanumeric barcodes skip the
  check digit test; duplicate barcodes warn only
  across products; variant image matching is exact,
  query string included.
* Zero dependencies, Python 3.9 or newer.
