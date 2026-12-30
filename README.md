# shopify-product-doctor

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://github.com/aamirtechs/shopify-product-doctor/blob/main/LICENSE) [![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](https://github.com/aamirtechs/shopify-product-doctor/issues)

A zero-dependency Python CLI that audits a Shopify
product CSV offline, before anything is imported
into a store. It accepts both header generations
(current: Title, URL handle, Price, Barcodes;
legacy: Handle, Body (HTML), Variant Price,
Variant Barcode) and catches two classes of
problem in one pass: the rows Shopify would skip
or reject during import, and the silent
corruptions Shopify accepts without a word.

Shopify checks a product file while importing.
Rows it cannot read are skipped and listed
afterwards, one import at a time, so fixing a
catalog becomes a loop of partial imports. Worse,
some mistakes never surface as errors at all: a
duplicate SKU, a compare-at price below the price,
a wholesale item live at 0.00, or a barcode a
spreadsheet rewrote as 7.89123E+12 all import
cleanly and break the store quietly. Hosted
validators exist, but they ask you to upload your
full catalog, prices and SKUs included, to a
third-party website. This tool runs on your own
machine, in CI, or inside an agency script, with
no account, no API key and no network.

Pair it with merchant-feed-doctor: fix the catalog
here, then preflight the Google Merchant Center
feed there. Missing barcodes flagged here are the
same missing GTINs that get products disapproved
there.

## Install

Requires Python 3.9 or newer. No dependencies
beyond the standard library.

```bash
pip install shopify-product-doctor
```

Or run it straight from the source checkout:

```bash
python3 shopify_product_doctor.py samples/sample.csv
```

## Usage

```bash
# Audit a product export (exit 1 if any error is found)
python3 shopify_product_doctor.py products.csv

# CI gate: fail on warnings too
python3 shopify_product_doctor.py products.csv --strict

# Machine-readable findings for a fixing spreadsheet
python3 shopify_product_doctor.py products.csv --format csv --out findings.csv
python3 shopify_product_doctor.py products.csv --json

# What changed since last week's export?
python3 shopify_product_doctor.py products.csv --diff last-week.csv

# Write a corrected copy applying safe fixes only (original untouched)
python3 shopify_product_doctor.py products.csv --fix products-fixed.csv
```

| Flag | Default | Meaning |
| --- | --- | --- |
| `csv_file` | required | Shopify product CSV path |
| `--format text\|json\|csv` | `text` | Report format; csv is one finding per row |
| `--json` | off | Shortcut for `--format json` |
| `--diff OLD.csv` | off | Compare products with an earlier export in text or JSON |
| `--check` | off | CI gate: exit 1 when any error is found |
| `--strict` | off | Exit 1 on warnings as well as errors |
| `--fail-on error\|warning\|never` | `error` | Fail level; `--strict` and `--check` override it |
| `--active-only` | off | Narrow missing barcode, zero price, no image and Google category warnings to active published products |
| `--verbose` | off | Expand summarised warnings into per-row findings |
| `--max-examples N` | `3` | Example handles per check code in text mode |
| `--out FILE` | stdout | Write the report to a file |
| `--fix OUT.csv` | off | Write a corrected copy with safe fixes only to `OUT.csv`; original file is never modified (see below) |

Exit codes: 0 clean at the fail level, 1 findings
at or above the fail level, 2 file or usage error
(missing file, missing Title or handle column,
unparseable CSV).

### Comparing exports

The positional file is the current export. `--diff OLD.csv`
matches products by handle, so moving a product to another
row doesn't count as a change. A renamed handle counts as
one removal and one addition.

The text report adds a **Product changes** section. With
`--json`, the extra `diff` object lists `added` and `removed`
handles and maps each `changed` handle to its changed fields:

```json
{
  "added": ["lamp"],
  "removed": ["chair"],
  "changed": {"desk": {"inventory_total": {"old": 4, "new": 7}}}
}
```

The comparison uses the first row's title and status,
variant count, minimum and maximum valid prices (decimal
strings, or `null` if none), and the sum of whole-number
inventory quantities. Image-only rows aren't variants.
Prices such as `10` and `10.00` compare equal.

Only the current export determines findings and the exit
gate. The CSV report remains findings-only. An unreadable
or unparseable comparison file is a file error (exit 2).

## Safe fixes with `--fix`

`--fix OUT.csv` writes a corrected copy of the
input to `OUT.csv`, applying only fixes that
cannot change meaning:

* trim whitespace from handles and unambiguous (singleton) SKUs;
* lowercase handles;
* rewrite a whole-number decimal inventory
  quantity such as `12.00` as `12` (fractional
  quantities such as `12.5` are left alone);
* rewrite a comma decimal price such as `18,50`
  as `18.50` when the value is unambiguous (one
  comma followed by one or two decimal digits,
  with no dot or thousands separator); and
* strip currency symbols (`$`, `€`, `£`, `¥`)
  from prices (Price, Compare-at price and Cost
  per item, including a value that also needs the
  comma-decimal rewrite above).

Every change is written to a change log (row,
column, before, after): printed after the text
report, included in JSON as `change_log` (with
`fixed_file` naming the copy), and sent to stderr
with `--format csv` so the CSV report stays
parseable. All columns are preserved, including
unknown and duplicate ones. Anything ambiguous —
duplicate SKUs, scientific notation barcodes or
SKUs, missing titles, thousands commas
(`1,098.90`), fractional inventory, negative or
non-numeric prices — is reported exactly as
without `--fix` and never guessed at. The
original file is never modified; `--fix` to the
input path itself (or to the `--out` report path)
is refused with exit code 2. The report and exit
code still describe the input file, so re-audit
the fixed copy to confirm the remaining findings.

## Input format

One Shopify product CSV. Required columns: Title,
and URL handle (or legacy Handle). Everything else
is optional; checks that need a missing column are
skipped and noted once as info. Unknown columns
are listed once as info, never an error. Header
matching is case-insensitive and trims whitespace.
Rows are grouped into products by handle: the
first row for a handle carries the product fields
and usually the first variant, later rows repeat
the handle for more variants, and image-only rows
carry the handle plus image fields.

Current and legacy headers map to the same fields:

| Field | Current header | Legacy header |
| --- | --- | --- |
| Handle | URL handle | Handle |
| Description | Description | Body (HTML) |
| Published | Published on online store | Published |
| SKU | SKU | Variant SKU |
| Barcodes | Barcodes | Barcode, Variant Barcode |
| Price | Price | Variant Price |
| Compare-at price | Compare-at price | Variant Compare At Price |
| Inventory quantity | Inventory quantity | Variant Inventory Qty |
| Inventory policy | Inventory policy | Variant Inventory Policy |
| Fulfillment service | Fulfillment service | Variant Fulfillment Service |
| Requires shipping | Requires shipping | Variant Requires Shipping |
| Taxable | Taxable | Variant Taxable |
| Weight | Weight (plus Weight unit) | Variant Grams |
| Product image | Product image URL | Image Src |
| Variant image | Variant image URL | Variant Image |

If both a current and a legacy name for one field
appear in one file, that is an error. Shopify
fails the whole import when Barcode and Barcodes
appear together (`both_barcode_columns`); the rule
is generalised to every field
(`duplicate_field_columns`). The report states the
header generation detected (current, legacy or
mixed) and, in JSON, the alias map used.

## What it checks

Errors: Shopify would skip the row, reject the
product, or fail the file.

| Code | Problem |
| --- | --- |
| `missing_title_first_row` | First row for a handle has a blank Title |
| `invalid_status` | Status outside active, draft, archived, or blank on the first row |
| `invalid_price` | Price non-numeric, with a currency symbol, a thousands comma (1,098.90), a comma decimal (18,50) or negative |
| `invalid_compare_at_price`, `invalid_cost` | Same price rules for compare-at price and cost per item |
| `invalid_inventory_qty` | Inventory quantity not a whole number (12.00 is the classic formatted-column case) |
| `invalid_inventory_policy` | Inventory policy outside deny, continue |
| `duplicate_option_tuple` | Two variants under one handle with the same option values, compared case-insensitively after trimming |
| `blank_option_value` | Blank Option1 value in a multi-variant product, or Default Title mixed with named options |
| `option_name_mismatch` | Rows disagree on an option name, or option values set with no option name |
| `too_many_options` | An Option4 column exists; Shopify allows three options |
| `too_many_variants` | More than 2,048 variants under one handle |
| `both_barcode_columns` | Barcode and Barcodes (or Variant Barcode and Barcodes) in one file |
| `duplicate_field_columns` | Current and legacy names for any other field in one file |
| `invalid_handle` | Handle with spaces or characters outside letters, numbers and dashes |
| `missing_handle` | A row with no handle at all |
| `invalid_published` | Published value outside true, false |
| `invalid_weight` | Weight non-numeric or negative, or weight unit outside g, kg, oz, lb |
| `invalid_boolean` | Requires shipping or Taxable outside true, false |
| `duplicate_image_position` | Same handle and image position with different URLs |
| `invalid_image_position` | Image position not a whole number |
| `smart_quotes_or_bom` | UTF-8 BOM or smart (curly) quotes in the header or values, once per file |

Warnings: Shopify accepts it, the merchant
probably does not want it.

| Code | Problem |
| --- | --- |
| `duplicate_sku` | Same SKU on two or more variant rows anywhere in the file |
| `missing_sku` | Variant rows with a blank SKU (summarised) |
| `scientific_notation_barcode_or_sku` | SKU or barcode like 7.89123E+12; the original digits are unrecoverable |
| `barcode_check_digit` | 8, 12, 13 or 14 digit barcode failing the GTIN check digit; gtin:, upc:, ean: and isbn: prefixes are parsed first |
| `barcode_unusual_length` | Numeric barcode that is not 8, 12, 13 or 14 digits |
| `duplicate_barcode` | Same barcode on variants of different products |
| `missing_barcode` | Active product variants with no barcode (summarised); the Merchant Center disapproval feeder |
| `too_many_barcodes` | More than 20 barcodes on one variant |
| `blank_price` | Blank Price on a variant row; Shopify defaults it to 0.00 |
| `price_too_many_decimals` | Price with more than two decimal places |
| `compare_at_below_price` | Compare-at price less than or equal to price, so no sale badge shows |
| `zero_price_active` | Price 0.00 on an active, published product |
| `cost_above_price` | Cost per item above price (negative margin) |
| `handle_title_collision` | Same handle used with two different titles; Shopify merges them |
| `title_handle_mismatch_rows` | Later rows repeat a different Vendor or Status than the first row |
| `invalid_handle` (warning) | Handle not lowercase; Shopify lowercases it on import |
| `no_image` | Product with no image URL on any row |
| `variant_image_not_in_gallery` | Variant image URL not among the product image URLs, exact string match, query string included |
| `image_not_https` | Image URL starting http:// or missing a scheme |
| `missing_image_alt` | Image rows with blank alt text (summarised) |
| `missing_seo_title`, `missing_seo_description` | Blank SEO fields (summarised) |
| `seo_title_too_long`, `seo_description_too_long` | SEO title over 70 or description over 320 characters |
| `missing_vendor`, `missing_type`, `missing_tags` | Blank vendor, type or tags (summarised coverage) |
| `too_many_tags` | More than 250 tags on one product |
| `too_many_images` | More than 250 image rows for one handle |
| `inventory_without_tracking_hint` | Inventory quantity set on an archived product |
| `requires_shipping_no_weight` | Requires shipping true with blank or zero weight |
| `google_category_missing` | Google product category column present but blank on active products (summarised) |

Info: unknown columns, and the list of checks
skipped because an optional column is absent.

Every finding carries the CSV row number (header
is row 1), the handle, a severity, a check code, a
plain message and a fix hint. Summarised warnings
are one finding whose count is the number of
affected rows or products; `--verbose` expands
them into per-row findings.

The report also prints a header block (rows,
products, variants, image rows, header generation,
health score), status and published splits, price
statistics (min, median, max, zero count),
inventory totals, a vendor table and a type table
(top 10 by products), a price summary by vendor, a
coverage table (SKU, barcode, image, alt text,
SEO title, vendor, tags as present percent),
findings grouped by check code with example
handles, and a top five fix list.

Health score: 100 minus (100 times the error
count plus 20 times the warning count) divided by
the number of data rows, floored at 0. Counts are
affected rows or products, so a summarised warning
affecting 40 variants counts 40. A clean file
scores 100.

## Sample output

Clean sample, 3 products and 7 variants
(`samples/clean.csv`, exit code 0):

```text
$ python3 shopify_product_doctor.py samples/clean.csv
shopify-product-doctor 1.0.0
File: samples/clean.csv
Rows: 8  Products: 3  Variants: 7  Image rows: 4
Header generation: current
Health score: 100/100 (100 minus (100 x errors + 20 x warnings) / rows)
Findings: 0 errors, 0 warnings, 0 info
Average variants per product: 2.33  Largest: blue-widget (3)
Status split: active 3
Published split: published 3
Prices: 7 priced variants, min 9.99, median 21.99, max 49.50, 0 at zero
Inventory: 244 total units, 1 out of stock, 0 negative

Vendor table (top 10)
Vendor                        Products  Variants
Acme                                 2         5
Globex                               1         2

Type table (top 10)
Type                          Products  Variants
Gadgets                              1         2
Gizmos                               1         2
Widgets                              1         3

Price summary by vendor
Vendor                         Priced        Min     Median        Max
Acme                                5       9.99      19.99      23.99
Globex                               2      49.50      49.50      49.50

Coverage
Field            Present     Total        %
sku                    7         7   100.0%
barcode                7         7   100.0%
image                  3         3   100.0%
image_alt              4         4   100.0%
seo_title              3         3   100.0%
vendor                 3         3   100.0%
tags                   3         3   100.0%

Findings by check code (count is affected rows or products; % is of data rows)
No findings. The file is clean.

Findings detail
None.
```

Dirty sample with seeded problems
(`samples/sample.csv`, exit code 1; header block
and findings by check code shown, vendor, type,
price and coverage tables and the per-finding
detail omitted):

```text
$ python3 shopify_product_doctor.py samples/sample.csv
shopify-product-doctor 1.0.0
File: samples/sample.csv
Rows: 11  Products: 4  Variants: 9  Image rows: 5
Header generation: mixed
Health score: 0/100 (100 minus (100 x errors + 20 x warnings) / rows)
Findings: 25 errors, 31 warnings, 0 info
Average variants per product: 2.25  Largest: Bad Handle (5)
Status split: active 2, archived 1, live 1
Published split: not published 2, published 2
Prices: 7 priced variants, min 0.00, median 29.99, max 84.99, 1 at zero
Inventory: 58 total units, 0 out of stock, 1 negative

Findings by check code (count is affected rows or products; % is of data rows)
[error] blank_option_value x2 (18.2%) examples: Bad Handle
[error] invalid_price x2 (18.2%) examples: Bad Handle
[error] invalid_weight x2 (18.2%) examples: Bad Handle, fancy-lamp
[error] option_name_mismatch x2 (18.2%) examples: Bad Handle
[error] both_barcode_columns x1 (9.1%) examples: -
[error] duplicate_field_columns x1 (9.1%) examples: -
[error] duplicate_image_position x1 (9.1%) examples: fancy-lamp
[error] duplicate_option_tuple x1 (9.1%) examples: Bad Handle
[error] invalid_boolean x1 (9.1%) examples: Bad Handle
[error] invalid_compare_at_price x1 (9.1%) examples: Bad Handle
[error] invalid_cost x1 (9.1%) examples: Bad Handle
[error] invalid_image_position x1 (9.1%) examples: Bad Handle
[error] invalid_inventory_policy x1 (9.1%) examples: Bad Handle
[error] invalid_inventory_qty x1 (9.1%) examples: Bad Handle
[error] invalid_published x1 (9.1%) examples: Bad Handle
[error] invalid_status x1 (9.1%) examples: Bad Handle
[error] missing_handle x1 (9.1%) examples: -
[error] missing_title_first_row x1 (9.1%) examples: Bad Handle
[error] smart_quotes_or_bom x1 (9.1%) examples: -
[error] too_many_options x1 (9.1%) examples: -
[warning] compare_at_below_price x2 (18.2%) examples: Bad Handle, ZERO-WIDGET
[warning] cost_above_price x2 (18.2%) examples: Bad Handle, ZERO-WIDGET
[warning] requires_shipping_no_weight x2 (18.2%) examples: ZERO-WIDGET, old-gizmo
[warning] title_handle_mismatch_rows x2 (18.2%) examples: fancy-lamp
[warning] variant_image_not_in_gallery x2 (18.2%) examples: Bad Handle
[warning] barcode_check_digit x1 (9.1%) examples: Bad Handle
[warning] duplicate_barcode x1 (9.1%) examples: fancy-lamp, old-gizmo
[warning] duplicate_sku x1 (9.1%) examples: Bad Handle
[warning] google_category_missing x1 (9.1%) examples: ZERO-WIDGET
[warning] handle_title_collision x1 (9.1%) examples: fancy-lamp
[warning] image_not_https x1 (9.1%) examples: Bad Handle
[warning] invalid_handle x1 (9.1%) examples: ZERO-WIDGET
[warning] inventory_without_tracking_hint x1 (9.1%) examples: old-gizmo
[warning] missing_barcode x1 (9.1%) examples: ZERO-WIDGET
[warning] missing_image_alt x1 (9.1%) examples: Bad Handle
[warning] missing_seo_description x1 (9.1%) examples: Bad Handle
[warning] missing_seo_title x1 (9.1%) examples: Bad Handle
[warning] missing_sku x1 (9.1%) examples: ZERO-WIDGET
[warning] missing_tags x1 (9.1%) examples: Bad Handle
[warning] missing_type x1 (9.1%) examples: Bad Handle
[warning] missing_vendor x1 (9.1%) examples: Bad Handle
[warning] no_image x1 (9.1%) examples: ZERO-WIDGET
[warning] scientific_notation_barcode_or_sku x1 (9.1%) examples: Bad Handle
[warning] seo_description_too_long x1 (9.1%) examples: ZERO-WIDGET
[warning] seo_title_too_long x1 (9.1%) examples: ZERO-WIDGET
[warning] zero_price_active x1 (9.1%) examples: ZERO-WIDGET

Top fixes
1. blank_option_value (2 affected): Give every variant an Option1 value.
2. invalid_price (2 affected): Remove the currency symbol; Shopify wants a plain number such as 29.99.
3. invalid_weight (2 affected): Write a plain number such as 0.5.
4. option_name_mismatch (2 affected): Use one Option1 name for the whole product.
```

The other samples: `samples/warnings-only.csv`
(2 products, 3 variants, 0 errors, 5 warnings;
exit 0 by default, exit 1 with `--strict`) and
`samples/legacy.csv` (legacy headers, 1 product,
2 variants, 0 errors, 0 warnings).

## Judgment calls

* A variant row is a row with any variant field
  set (option value, SKU, barcode, price,
  compare-at, cost, inventory, variant image), or
  the first row for a handle. A later row with only
  handle and image fields is an image row. A
  product whose first row sets no variant fields
  still has one default variant.
* Status, Published, Title, Vendor, Type, Tags and
  the SEO fields are read from the first row for a
  handle. Blank Status there is an error when the
  column exists. Blank Published is treated as not
  published, not an error. A different Title on a
  later row warns once as `handle_title_collision`;
  `title_handle_mismatch_rows` covers Vendor and
  Status, so one difference is never reported
  twice.
* A blank Price is a warning, not an error, because
  Shopify defaults it to 0.00. Prices with more
  than two decimal places warn.
* Negative inventory quantity is allowed (oversell
  history) and counted in the summary; only a
  non-whole number such as 12.00 is an error.
* Duplicate option tuples compare case-insensitively
  after trimming. Duplicate SKUs compare exactly
  after trimming, because SKUs are case-sensitive
  in most warehouse systems.
* The Barcodes cell may hold several barcodes
  separated by semicolons, each with an optional
  gtin:, upc:, ean: or isbn: prefix. Alphanumeric
  barcodes (internal Code 128 labels) are not
  check-digit tested. Duplicate barcodes warn only
  across different products.
* A UTF-8 BOM or smart quotes are one
  `smart_quotes_or_bom` error per file with row
  examples, not a crash; the file still parses.
* Variant image URLs compare to gallery URLs as
  exact strings, query string included, because
  that is how Shopify matches them. The same image
  position twice with the same URL passes.
* Without `--active-only`, `missing_barcode` covers
  active products whether published or not,
  `zero_price_active` requires active and published
  (active alone when the Published column is
  absent, since the file cannot prove the product
  is unpublished), and `no_image` covers every
  product.

## Tests

```bash
python3 -m unittest discover -s tests
```

89 tests cover every check plus boundary cases:
250 and 251 tags, 2,048 and 2,049 variants
(generated in the test), GTIN-8, 12, 13 and 14
check digits, price and inventory parsing edges,
legacy, current and mixed headers, BOM and smart
quotes, product comparisons, the CLI exit codes,
and `--fix` on both `samples/sample.csv` (12.00 to
12, 18,50 to 18.50, no new findings on re-audit)
and `samples/clean.csv` (identical copy, empty
change log).

## License

MIT, Copyright 2026 Amir Hussain. See LICENSE.
