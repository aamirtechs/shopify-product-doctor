import csv
import io
import json
import sys
import tempfile
import unittest
from collections import Counter
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import shopify_product_doctor as spd

ROOT = Path(__file__).resolve().parent.parent
IMG = "https://cdn.example.com/images/widget.jpg"

HEADER = [
    "Title", "URL handle", "Vendor", "Type", "Tags",
    "Published on online store", "Status", "Option1 name",
    "Option1 value", "Option2 name", "Option2 value", "SKU",
    "Barcodes", "Price", "Compare-at price", "Cost per item",
    "Inventory quantity", "Inventory policy", "Requires shipping",
    "Taxable", "Weight", "Weight unit", "Product image URL",
    "Image position", "Image alt text", "Variant image URL",
    "SEO title", "SEO description",
    "Google Shopping / Google Product Category",
]


def base_row(**overrides):
    row = {
        "Title": "Blue Widget", "URL handle": "blue-widget",
        "Vendor": "Acme", "Type": "Widgets", "Tags": "widget, blue",
        "Published on online store": "true", "Status": "active",
        "Option1 name": "Size", "Option1 value": "Small",
        "SKU": "BW-S", "Barcodes": "111111111117", "Price": "19.99",
        "Compare-at price": "24.99", "Cost per item": "8.00",
        "Inventory quantity": "40", "Inventory policy": "deny",
        "Requires shipping": "true", "Taxable": "true",
        "Weight": "0.5", "Weight unit": "kg",
        "Product image URL": IMG, "Image position": "1",
        "Image alt text": "Blue widget", "Variant image URL": IMG,
        "SEO title": "Blue Widget", "SEO description": "A blue widget.",
        "Google Shopping / Google Product Category": "Hardware",
    }
    row.update(overrides)
    return row


def variant_row(**overrides):
    row = {h: "" for h in HEADER}
    row.update({
        "URL handle": "blue-widget", "Option1 value": "Medium",
        "SKU": "BW-M", "Barcodes": "2222222222222", "Price": "21.99",
        "Cost per item": "9.00", "Inventory quantity": "25",
        "Inventory policy": "deny", "Requires shipping": "true",
        "Taxable": "true", "Weight": "0.5", "Weight unit": "kg",
        "Variant image URL": IMG,
    })
    row.update(overrides)
    return row


def write_csv(rows, header=HEADER, bom=False, raw=None):
    handle = tempfile.NamedTemporaryFile(
        "w", suffix=".csv", delete=False, newline="",
        encoding="utf-8-sig" if bom else "utf-8")
    if raw is not None:
        handle.write(raw)
    else:
        writer = csv.DictWriter(handle, fieldnames=header)
        writer.writeheader()
        for row in rows:
            writer.writerow({h: row.get(h, "") for h in header})
    handle.close()
    return handle.name


def audit(rows, header=HEADER, **kwargs):
    return spd.audit_file(write_csv(rows, header), **kwargs)


def codes(auditor):
    return Counter(f.code for f in auditor.findings)


def severities(auditor, code):
    return [f.severity for f in auditor.findings if f.code == code]


def read_records(path):
    with Path(path).open(newline="", encoding="utf-8") as fh:
        return list(csv.reader(fh))


def finding_totals(auditor):
    totals = Counter()
    for finding in auditor.findings:
        totals[(finding.severity, finding.code)] += finding.count
    return totals


def fixed_path_for(path):
    # Outputs live in a temp file, never beside the samples,
    # so running the tests leaves the checkout clean.
    handle = tempfile.NamedTemporaryFile(
        "w", suffix=".csv", delete=False)
    handle.close()
    return handle.name + ".fixed.csv"


class SampleFilesTest(unittest.TestCase):
    def test_clean_sample_scores_100(self):
        auditor = spd.audit_file(ROOT / "samples" / "clean.csv")
        summary = auditor.summary()
        self.assertEqual(summary["products"], 3)
        self.assertEqual(summary["variants"], 7)
        self.assertEqual(summary["errors"], 0)
        self.assertEqual(summary["warnings"], 0)
        self.assertEqual(summary["health_score"], 100)
        self.assertEqual(summary["header_generation"], "current")
        with redirect_stdout(io.StringIO()):
            self.assertEqual(
                spd.main([str(ROOT / "samples" / "clean.csv")]), 0)

    def test_warnings_only_sample(self):
        path = str(ROOT / "samples" / "warnings-only.csv")
        auditor = spd.audit_file(path)
        self.assertEqual(auditor.summary()["errors"], 0)
        self.assertEqual(auditor.summary()["warnings"], 5)
        self.assertEqual(
            set(codes(auditor)),
            {"duplicate_sku", "compare_at_below_price", "missing_barcode",
             "missing_seo_title", "no_image"})
        with redirect_stdout(io.StringIO()):
            self.assertEqual(spd.main([path]), 0)
            self.assertEqual(spd.main([path, "--strict"]), 1)
            self.assertEqual(spd.main([path, "--check"]), 0)

    def test_legacy_sample(self):
        auditor = spd.audit_file(ROOT / "samples" / "legacy.csv")
        summary = auditor.summary()
        self.assertEqual(summary["header_generation"], "legacy")
        self.assertEqual(summary["products"], 1)
        self.assertEqual(summary["variants"], 2)
        self.assertEqual(summary["errors"], 0)
        self.assertEqual(summary["warnings"], 0)
        self.assertEqual(summary["alias_map_used"]["Handle"], "handle")
        self.assertEqual(summary["alias_map_used"]["Variant Price"], "price")

    def test_dirty_sample_exercises_error_codes(self):
        auditor = spd.audit_file(ROOT / "samples" / "sample.csv")
        found = {f.code for f in auditor.findings
                 if f.severity == "error"}
        expected = {
            "missing_title_first_row", "invalid_status", "invalid_price",
            "invalid_inventory_qty", "invalid_inventory_policy",
            "duplicate_option_tuple", "blank_option_value",
            "option_name_mismatch", "too_many_options",
            "both_barcode_columns", "invalid_handle", "invalid_published",
            "invalid_weight", "duplicate_image_position",
            "smart_quotes_or_bom", "duplicate_field_columns",
            "missing_handle", "invalid_boolean",
            "invalid_image_position", "invalid_compare_at_price",
            "invalid_cost",
        }
        # too_many_variants is generated in a test below, not stored
        # as a 2,049 row fixture.
        self.assertTrue(expected.issubset(found),
                        "missing: %s" % (expected - found))
        self.assertGreater(auditor.summary()["errors"], 0)
        with redirect_stdout(io.StringIO()):
            self.assertEqual(
                spd.main([str(ROOT / "samples" / "sample.csv")]), 1)


class HeaderTest(unittest.TestCase):
    def test_legacy_headers_map(self):
        header = ["Handle", "Title", "Body (HTML)", "Variant SKU",
                  "Variant Barcode", "Variant Price", "Image Src",
                  "Variant Image"]
        row = {"Handle": "lamp", "Title": "Lamp", "Body (HTML)": "<p>x</p>",
               "Variant SKU": "L-1", "Variant Barcode": "96385074",
               "Variant Price": "9.99", "Image Src": IMG,
               "Variant Image": IMG}
        auditor = audit([row], header=header)
        self.assertEqual(auditor.summary()["header_generation"], "legacy")
        self.assertNotIn("invalid_price", codes(auditor))

    def test_mixed_headers(self):
        header = ["Title", "Handle", "Price", "Variant SKU"]
        row = {"Title": "Lamp", "Handle": "lamp", "Price": "9.99",
               "Variant SKU": "L-1"}
        auditor = audit([row], header=header)
        self.assertEqual(auditor.summary()["header_generation"], "mixed")

    def test_both_barcode_columns_is_error(self):
        header = ["Title", "URL handle", "Barcode", "Barcodes"]
        row = {"Title": "Lamp", "URL handle": "lamp",
               "Barcode": "96385074", "Barcodes": "96385074"}
        auditor = audit([row], header=header)
        self.assertEqual(severities(auditor, "both_barcode_columns"),
                         ["error"])

    def test_variant_barcode_plus_barcodes_is_error(self):
        header = ["Title", "Handle", "Variant Barcode", "Barcodes"]
        row = {"Title": "Lamp", "Handle": "lamp",
               "Variant Barcode": "96385074", "Barcodes": "96385074"}
        auditor = audit([row], header=header)
        self.assertIn("both_barcode_columns", codes(auditor))

    def test_duplicate_field_columns_is_error(self):
        header = ["Title", "URL handle", "Price", "Variant Price"]
        row = {"Title": "Lamp", "URL handle": "lamp", "Price": "9.99",
               "Variant Price": "8.99"}
        auditor = audit([row], header=header)
        self.assertIn("duplicate_field_columns", codes(auditor))

    def test_header_case_and_whitespace_insensitive(self):
        header = [" title ", "URL HANDLE", "price"]
        row = {" title ": "Lamp", "URL HANDLE": "lamp", "price": "9.99"}
        auditor = audit([row], header=header)
        self.assertEqual(auditor.summary()["products"], 1)
        self.assertNotIn("invalid_price", codes(auditor))

    def test_unknown_column_is_info(self):
        header = HEADER + ["Internal Notes"]
        row = base_row()
        row["Internal Notes"] = "hello"
        auditor = audit([row], header=header)
        self.assertEqual(severities(auditor, "unknown_columns"), ["info"])
        self.assertEqual(auditor.summary()["errors"], 0)

    def test_missing_title_column_exit_2(self):
        path = write_csv([{"URL handle": "lamp"}], header=["URL handle"])
        with self.assertRaises(spd.UsageError):
            spd.audit_file(path)
        self.assertEqual(spd.main([path]), 2)

    def test_missing_handle_column_exit_2(self):
        path = write_csv([{"Title": "Lamp"}], header=["Title"])
        self.assertEqual(spd.main([path]), 2)

    def test_empty_and_header_only_files(self):
        empty = write_csv([], raw="")
        self.assertEqual(spd.main([empty]), 2)
        header_only = write_csv([], header=HEADER)
        auditor = spd.audit_file(header_only)
        self.assertEqual(auditor.summary()["products"], 0)
        with redirect_stdout(io.StringIO()):
            self.assertEqual(spd.main([header_only]), 0)

    def test_bom_is_finding_not_crash(self):
        path = write_csv([base_row()], bom=True)
        auditor = spd.audit_file(path)
        self.assertIn("smart_quotes_or_bom", codes(auditor))
        self.assertEqual(auditor.summary()["products"], 1)

    def test_smart_quote_in_title(self):
        auditor = audit([base_row(Title="\u201cFancy\u201d Widget")])
        self.assertIn("smart_quotes_or_bom", codes(auditor))

    def test_quoted_commas_and_blank_trailing_lines(self):
        path = write_csv([base_row()], raw=None)
        with open(path, "a", encoding="utf-8") as fh:
            fh.write("\n\n")
        auditor = spd.audit_file(path)
        self.assertEqual(auditor.summary()["rows"], 1)
        self.assertEqual(auditor.summary()["errors"], 0)


class ProductChecksTest(unittest.TestCase):
    def test_missing_title_first_row(self):
        auditor = audit([base_row(Title="")])
        self.assertEqual(severities(auditor, "missing_title_first_row"),
                         ["error"])

    def test_title_on_later_row_only_still_errors(self):
        auditor = audit([base_row(Title=""),
                         variant_row(Title="Blue Widget")])
        self.assertIn("missing_title_first_row", codes(auditor))

    def test_invalid_and_blank_status(self):
        for status in ("live", "", "ACTIVE-ish"):
            auditor = audit([base_row(Status=status)])
            self.assertIn("invalid_status", codes(auditor), status)
        for status in ("active", "draft", "archived", "Active"):
            auditor = audit([base_row(Status=status)])
            self.assertNotIn("invalid_status", codes(auditor), status)

    def test_invalid_published(self):
        auditor = audit([base_row(**{"Published on online store": "maybe"})])
        self.assertIn("invalid_published", codes(auditor))
        auditor = audit([base_row(**{"Published on online store": ""})])
        self.assertNotIn("invalid_published", codes(auditor))

    def test_handle_spaces_error_uppercase_warning(self):
        auditor = audit([base_row(**{"URL handle": "Blue Widget"})])
        self.assertEqual(severities(auditor, "invalid_handle"), ["error"])
        auditor = audit([base_row(**{"URL handle": "BLUE-WIDGET"})])
        self.assertEqual(severities(auditor, "invalid_handle"), ["warning"])
        auditor = audit([base_row(**{"URL handle": "blue_widget"})])
        self.assertEqual(severities(auditor, "invalid_handle"), ["error"])
        auditor = audit([base_row()])
        self.assertNotIn("invalid_handle", codes(auditor))

    def test_missing_handle_row(self):
        auditor = audit([base_row(**{"URL handle": ""})])
        self.assertIn("missing_handle", codes(auditor))

    def test_handle_title_collision(self):
        auditor = audit([base_row(),
                         variant_row(Title="Other Widget")])
        self.assertIn("handle_title_collision", codes(auditor))

    def test_mismatch_vendor_and_status_rows(self):
        auditor = audit([base_row(),
                         variant_row(Vendor="OtherCo", Status="draft")])
        self.assertEqual(codes(auditor)["title_handle_mismatch_rows"], 2)
        # Same title difference is reported once, as collision.
        auditor = audit([base_row(), variant_row(Title="Other")])
        self.assertNotIn("title_handle_mismatch_rows", codes(auditor))

    def test_tags_boundary_250_251(self):
        tags250 = ", ".join("tag%d" % i for i in range(250))
        auditor = audit([base_row(Tags=tags250)])
        self.assertNotIn("too_many_tags", codes(auditor))
        tags251 = ", ".join("tag%d" % i for i in range(251))
        auditor = audit([base_row(Tags=tags251)])
        self.assertIn("too_many_tags", codes(auditor))

    def test_seo_length_boundaries(self):
        auditor = audit([base_row(**{"SEO title": "x" * 70,
                                     "SEO description": "y" * 320})])
        self.assertNotIn("seo_title_too_long", codes(auditor))
        self.assertNotIn("seo_description_too_long", codes(auditor))
        auditor = audit([base_row(**{"SEO title": "x" * 71,
                                     "SEO description": "y" * 321})])
        self.assertIn("seo_title_too_long", codes(auditor))
        self.assertIn("seo_description_too_long", codes(auditor))

    def test_missing_coverage_summarised_and_verbose(self):
        rows = [base_row(Vendor="", Type="", Tags="",
                         **{"SEO title": "", "SEO description": ""})]
        auditor = audit(rows)
        for code in ("missing_vendor", "missing_type", "missing_tags",
                     "missing_seo_title", "missing_seo_description"):
            self.assertIn(code, codes(auditor))
            finding = next(f for f in auditor.findings if f.code == code)
            self.assertEqual(finding.count, 1)
        verbose = audit(rows, verbose=True)
        finding = next(f for f in verbose.findings
                       if f.code == "missing_vendor")
        self.assertEqual(finding.handle, "blue-widget")
        self.assertEqual(finding.row, 2)


class OptionChecksTest(unittest.TestCase):
    def test_single_default_title_passes(self):
        auditor = audit([base_row(**{"Option1 name": "Title",
                                     "Option1 value": "Default Title"})])
        self.assertNotIn("blank_option_value", codes(auditor))
        self.assertNotIn("duplicate_option_tuple", codes(auditor))

    def test_blank_option_value_multi_variant(self):
        auditor = audit([base_row(),
                         variant_row(**{"Option1 value": ""})])
        self.assertIn("blank_option_value", codes(auditor))

    def test_default_title_mixed_with_named(self):
        auditor = audit([base_row(**{"Option1 value": "Default Title"}),
                         variant_row()])
        self.assertIn("blank_option_value", codes(auditor))

    def test_duplicate_tuple_case_and_space(self):
        auditor = audit([base_row(),
                         variant_row(**{"Option1 value": " small "})])
        self.assertIn("duplicate_option_tuple", codes(auditor))

    def test_option_name_mismatch_rows(self):
        auditor = audit([base_row(),
                         variant_row(**{"Option1 name": "Colour"})])
        self.assertIn("option_name_mismatch", codes(auditor))

    def test_option2_value_without_option1_name(self):
        auditor = audit([base_row(**{"Option1 name": "",
                                     "Option2 value": "Large"})])
        self.assertIn("option_name_mismatch", codes(auditor))

    def test_too_many_options_column(self):
        header = HEADER + ["Option4 name", "Option4 value"]
        row = base_row()
        row["Option4 name"] = "Wrap"
        row["Option4 value"] = "Gift"
        auditor = audit([row], header=header)
        self.assertEqual(codes(auditor)["too_many_options"], 1)

    def _many_variants(self, count):
        rows = [base_row(Status="draft",
                         **{"Published on online store": "false"})]
        for i in range(1, count):
            rows.append(variant_row(**{
                "Option1 value": "Size %d" % i, "SKU": "BW-%d" % i,
                "Barcodes": ""}))
        return rows

    def test_variants_boundary_2048_2049(self):
        auditor = audit(self._many_variants(2048))
        self.assertNotIn("too_many_variants", codes(auditor))
        self.assertEqual(auditor.summary()["variants"], 2048)
        auditor = audit(self._many_variants(2049))
        self.assertIn("too_many_variants", codes(auditor))


class PriceInventoryTest(unittest.TestCase):
    def test_price_forms(self):
        cases = [
            ("29.99", None), ("29", None), ("0.00", "zero_price_active"),
            ("$29.99", "invalid_price"), ("1,098.90", "invalid_price"),
            ("18,50", "invalid_price"), ("-1.00", "invalid_price"),
            ("abc", "invalid_price"), ("", "blank_price"),
            ("10.999", "price_too_many_decimals"),
        ]
        for price, expected in cases:
            auditor = audit([base_row(Price=price,
                                      **{"Compare-at price": "",
                                         "Cost per item": ""})])
            if expected is None:
                self.assertNotIn("invalid_price", codes(auditor), price)
            else:
                self.assertIn(expected, codes(auditor), price)

    def test_comma_decimal_hint(self):
        auditor = audit([base_row(Price="18,50")])
        finding = next(f for f in auditor.findings
                       if f.code == "invalid_price")
        self.assertIn("18.50", finding.hint)

    def test_zero_price_draft_and_unpublished_pass(self):
        auditor = audit([base_row(Price="0.00", Status="draft",
                                  **{"Compare-at price": "",
                                     "Cost per item": ""})])
        self.assertNotIn("zero_price_active", codes(auditor))
        auditor = audit([base_row(
            Price="0.00",
            **{"Published on online store": "false",
               "Compare-at price": "", "Cost per item": ""})])
        self.assertNotIn("zero_price_active", codes(auditor))

    def test_compare_at_equal_warns_one_cent_above_passes(self):
        auditor = audit([base_row(**{"Compare-at price": "19.99"})])
        self.assertIn("compare_at_below_price", codes(auditor))
        auditor = audit([base_row(**{"Compare-at price": "20.00"})])
        self.assertNotIn("compare_at_below_price", codes(auditor))

    def test_cost_equal_passes_above_warns(self):
        auditor = audit([base_row(**{"Cost per item": "19.99"})])
        self.assertNotIn("cost_above_price", codes(auditor))
        auditor = audit([base_row(**{"Cost per item": "20.00"})])
        self.assertIn("cost_above_price", codes(auditor))

    def test_invalid_compare_and_cost(self):
        auditor = audit([base_row(**{"Compare-at price": "$30",
                                     "Cost per item": "1,000.00"})])
        self.assertIn("invalid_compare_at_price", codes(auditor))
        self.assertIn("invalid_cost", codes(auditor))

    def test_inventory_forms(self):
        cases = [("12", None), ("12.00", "invalid_inventory_qty"),
                 ("12.5", "invalid_inventory_qty"),
                 ("abc", "invalid_inventory_qty"), ("", None),
                 ("-3", None)]
        for qty, expected in cases:
            auditor = audit([base_row(**{"Inventory quantity": qty})])
            if expected is None:
                self.assertNotIn("invalid_inventory_qty",
                                 codes(auditor), qty)
            else:
                self.assertIn(expected, codes(auditor), qty)

    def test_decimal_inventory_hint_writes_whole_number(self):
        auditor = audit([base_row(**{"Inventory quantity": "12.00"})])
        finding = next(f for f in auditor.findings
                       if f.code == "invalid_inventory_qty")
        self.assertIn("12", finding.hint)

    def test_negative_inventory_counted_in_summary(self):
        auditor = audit([base_row(**{"Inventory quantity": "-3"})])
        inv = auditor.summary()["inventory"]
        self.assertEqual(inv["negative_inventory_variants"], 1)
        self.assertEqual(inv["total_units"], -3)

    def test_inventory_policy(self):
        for policy in ("deny", "continue", ""):
            auditor = audit([base_row(**{"Inventory policy": policy})])
            self.assertNotIn("invalid_inventory_policy",
                             codes(auditor), policy)
        auditor = audit([base_row(**{"Inventory policy": "sometimes"})])
        self.assertIn("invalid_inventory_policy", codes(auditor))

    def test_archived_inventory_warns(self):
        auditor = audit([base_row(Status="archived")])
        self.assertIn("inventory_without_tracking_hint", codes(auditor))

    def test_weight_and_unit(self):
        auditor = audit([base_row(Weight="-1")])
        self.assertIn("invalid_weight", codes(auditor))
        auditor = audit([base_row(Weight="heavy")])
        self.assertIn("invalid_weight", codes(auditor))
        auditor = audit([base_row(**{"Weight unit": "stone"})])
        self.assertIn("invalid_weight", codes(auditor))
        for unit in ("g", "kg", "oz", "lb"):
            auditor = audit([base_row(**{"Weight unit": unit})])
            self.assertNotIn("invalid_weight", codes(auditor), unit)

    def test_requires_shipping_no_weight(self):
        auditor = audit([base_row(Weight="")])
        self.assertIn("requires_shipping_no_weight", codes(auditor))
        auditor = audit([base_row(Weight="0")])
        self.assertIn("requires_shipping_no_weight", codes(auditor))
        auditor = audit([base_row(Weight="",
                                  **{"Requires shipping": "false"})])
        self.assertNotIn("requires_shipping_no_weight", codes(auditor))

    def test_invalid_booleans(self):
        auditor = audit([base_row(**{"Requires shipping": "maybe",
                                     "Taxable": "perhaps"})])
        self.assertEqual(codes(auditor)["invalid_boolean"], 2)


class SkuBarcodeTest(unittest.TestCase):
    def test_duplicate_sku_across_and_within_products(self):
        auditor = audit([base_row(), variant_row(SKU="BW-S")])
        self.assertIn("duplicate_sku", codes(auditor))
        other = base_row(Title="Red Gadget",
                         **{"URL handle": "red-gadget", "SKU": "BW-S",
                            "Barcodes": "555555555555",
                            "Product image URL":
                                "https://cdn.example.com/r.jpg",
                            "Variant image URL":
                                "https://cdn.example.com/r.jpg"})
        auditor = audit([base_row(), other])
        finding = next(f for f in auditor.findings
                       if f.code == "duplicate_sku")
        self.assertIn("red-gadget", finding.message)

    def test_missing_sku_summarised(self):
        auditor = audit([base_row(SKU=""), variant_row(SKU="")])
        finding = next(f for f in auditor.findings
                       if f.code == "missing_sku")
        self.assertEqual(finding.count, 2)
        verbose = audit([base_row(SKU=""), variant_row(SKU="")],
                        verbose=True)
        self.assertEqual(codes(verbose)["missing_sku"], 2)

    def test_scientific_notation_sku_and_barcode(self):
        auditor = audit([base_row(SKU="7.89123E+12")])
        self.assertIn("scientific_notation_barcode_or_sku", codes(auditor))
        auditor = audit([base_row(Barcodes="8.83187E+11")])
        finding = next(
            f for f in auditor.findings
            if f.code == "scientific_notation_barcode_or_sku")
        self.assertIn("unrecoverable", finding.message)

    def test_gtin_check_digits_all_lengths(self):
        valid = ["96385074", "036000291452", "4006381333931",
                 "12345678901231"]
        for barcode in valid:
            auditor = audit([base_row(Barcodes=barcode)])
            self.assertNotIn("barcode_check_digit", codes(auditor),
                             barcode)
            broken = barcode[:-1] + str((int(barcode[-1]) + 1) % 10)
            auditor = audit([base_row(Barcodes=broken)])
            self.assertIn("barcode_check_digit", codes(auditor), broken)

    def test_barcode_prefixes_parsed(self):
        self.assertEqual(
            spd.parse_barcodes("gtin:850004123010;upc:850004123010"),
            ["850004123010", "850004123010"])
        auditor = audit([base_row(
            Barcodes="gtin:850004123010;upc:85000412301")])
        # The 12 digit gtin passes; the 11 digit upc is unusual.
        self.assertNotIn("barcode_check_digit", codes(auditor))
        self.assertIn("barcode_unusual_length", codes(auditor))

    def test_alphanumeric_barcode_not_check_digit_tested(self):
        auditor = audit([base_row(Barcodes="INT-LABEL-42")])
        self.assertNotIn("barcode_check_digit", codes(auditor))
        self.assertNotIn("barcode_unusual_length", codes(auditor))

    def test_duplicate_barcode_across_products_only(self):
        auditor = audit([base_row(),
                         variant_row(Barcodes="111111111117")])
        self.assertNotIn("duplicate_barcode", codes(auditor))
        other = base_row(Title="Red Gadget",
                         **{"URL handle": "red-gadget", "SKU": "RG-1",
                            "Product image URL":
                                "https://cdn.example.com/r.jpg",
                            "Variant image URL":
                                "https://cdn.example.com/r.jpg"})
        auditor = audit([base_row(), other])
        self.assertIn("duplicate_barcode", codes(auditor))

    def test_missing_barcode_active_only_and_active_only_flag(self):
        auditor = audit([base_row(Barcodes="")])
        self.assertIn("missing_barcode", codes(auditor))
        auditor = audit([base_row(Barcodes="", Status="draft")])
        self.assertNotIn("missing_barcode", codes(auditor))
        unpublished = [base_row(
            Barcodes="", **{"Published on online store": "false"})]
        self.assertIn("missing_barcode", codes(audit(unpublished)))
        self.assertNotIn("missing_barcode",
                         codes(audit(unpublished, active_only=True)))

    def test_too_many_barcodes(self):
        barcodes = ";".join("11111111111%d" % (i % 10) for i in range(21))
        auditor = audit([base_row(Barcodes=barcodes)])
        self.assertIn("too_many_barcodes", codes(auditor))
        barcodes = ";".join("11111111111%d" % (i % 10) for i in range(20))
        auditor = audit([base_row(Barcodes=barcodes)])
        self.assertNotIn("too_many_barcodes", codes(auditor))

    def test_google_category_missing_and_active_only(self):
        key = "Google Shopping / Google Product Category"
        auditor = audit([base_row(**{key: ""})])
        self.assertIn("google_category_missing", codes(auditor))
        unpublished = [base_row(
            **{key: "", "Published on online store": "false"})]
        self.assertNotIn("google_category_missing",
                         codes(audit(unpublished, active_only=True)))


class ImageChecksTest(unittest.TestCase):
    def test_no_image_and_active_only(self):
        rows = [base_row(**{"Product image URL": "",
                            "Variant image URL": "",
                            "Published on online store": "false"})]
        self.assertIn("no_image", codes(audit(rows)))
        self.assertNotIn("no_image", codes(audit(rows, active_only=True)))

    def test_duplicate_position_same_url_passes(self):
        image_row = {h: "" for h in HEADER}
        image_row.update({"URL handle": "blue-widget",
                          "Product image URL": IMG, "Image position": "1",
                          "Image alt text": "Blue widget again"})
        auditor = audit([base_row(), image_row])
        self.assertNotIn("duplicate_image_position", codes(auditor))

    def test_duplicate_position_different_url_errors(self):
        image_row = {h: "" for h in HEADER}
        image_row.update({
            "URL handle": "blue-widget",
            "Product image URL": "https://cdn.example.com/other.jpg",
            "Image position": "1", "Image alt text": "Other"})
        auditor = audit([base_row(), image_row])
        self.assertIn("duplicate_image_position", codes(auditor))
        # The image-only row is not counted as a variant.
        self.assertEqual(auditor.summary()["variants"], 1)
        self.assertEqual(auditor.summary()["image_rows"], 2)

    def test_invalid_image_position(self):
        auditor = audit([base_row(**{"Image position": "first"})])
        self.assertIn("invalid_image_position", codes(auditor))

    def test_variant_image_not_in_gallery_query_string(self):
        auditor = audit([base_row(**{"Variant image URL": IMG + "?v=2"})])
        self.assertIn("variant_image_not_in_gallery", codes(auditor))
        auditor = audit([base_row()])
        self.assertNotIn("variant_image_not_in_gallery", codes(auditor))

    def test_image_not_https(self):
        auditor = audit([base_row(**{
            "Product image URL": "http://cdn.example.com/w.jpg",
            "Variant image URL": "http://cdn.example.com/w.jpg"})])
        self.assertEqual(codes(auditor)["image_not_https"], 2)
        auditor = audit([base_row(**{
            "Product image URL": "cdn.example.com/w.jpg",
            "Variant image URL": "cdn.example.com/w.jpg"})])
        self.assertIn("image_not_https", codes(auditor))

    def test_missing_image_alt_summarised(self):
        auditor = audit([base_row(**{"Image alt text": ""})])
        finding = next(f for f in auditor.findings
                       if f.code == "missing_image_alt")
        self.assertEqual(finding.count, 1)

    def test_too_many_images(self):
        rows = [base_row()]
        for i in range(2, 252):
            image_row = {h: "" for h in HEADER}
            image_row.update({
                "URL handle": "blue-widget",
                "Product image URL":
                    "https://cdn.example.com/images/%d.jpg" % i,
                "Image position": str(i), "Image alt text": "View %d" % i})
            rows.append(image_row)
        auditor = audit(rows)
        self.assertEqual(auditor.summary()["image_rows"], 251)
        self.assertIn("too_many_images", codes(auditor))


class ProductDiffTest(unittest.TestCase):
    def run_cli(self, *args):
        output = io.StringIO()
        with redirect_stdout(output):
            code = spd.main(list(args))
        return code, output.getvalue()

    def test_clean_export_against_itself(self):
        path = str(ROOT / "samples" / "clean.csv")
        code, report = self.run_cli(path, "--diff", path, "--json")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(report)["diff"],
                         {"added": [], "removed": [], "changed": {}})

    def test_added_removed_and_one_price_change(self):
        old = write_csv([base_row(**{"URL handle": "retired"}), base_row()])
        current = write_csv([base_row(Price="20.00"),
                             base_row(**{"URL handle": "new"})])
        _, report = self.run_cli(current, "--diff", old, "--format", "json")
        self.assertEqual(json.loads(report)["diff"], {
            "added": ["new"], "removed": ["retired"],
            "changed": {"blue-widget": {
                "price_range": {"old": ["19.99", "19.99"],
                                "new": ["20.00", "20.00"]}}},
        })
        _, text = self.run_cli(current, "--diff", old)
        self.assertIn("Product changes (old -> current)", text)
        self.assertIn("Added: new\nRemoved: retired\nChanged: 1", text)
        self.assertIn('blue-widget price_range: ["19.99", "19.99"] -> '
                      '["20.00", "20.00"]', text)

    def test_aggregate_variants_but_not_image_rows(self):
        old = audit([base_row(), {"URL handle": "blue-widget",
                                  "Product image URL": IMG}])
        current = audit([base_row(Title="Widget", Status="draft"),
                         variant_row(**{"Inventory quantity": "-3"})])
        self.assertEqual(spd.diff_products(old, current)["changed"], {
            "blue-widget": {
                "title": {"old": "Blue Widget", "new": "Widget"},
                "status": {"old": "active", "new": "draft"},
                "variant_count": {"old": 1, "new": 2},
                "price_range": {"old": ["19.99", "19.99"],
                                "new": ["19.99", "21.99"]},
                "inventory_total": {"old": 40, "new": 37},
            },
        })

    def test_legacy_columns_and_numeric_price_equality(self):
        legacy = {"Title": "Blue Widget", "Handle": "blue-widget",
                  "Status": "ACTIVE", "Variant Price": "20",
                  "Variant Inventory Qty": "40"}
        old = audit([legacy], header=list(legacy))
        current = audit([base_row(Price="20.00")])
        self.assertEqual(spd.diff_products(old, current)["changed"], {})

    def test_only_current_findings_affect_the_gate(self):
        clean = write_csv([base_row()])
        dirty = write_csv([base_row(Price="$5")])
        for current, old, expected in [(clean, dirty, 0), (dirty, clean, 1)]:
            args = (current, "--strict", "--json")
            code, plain = self.run_cli(*args)
            self.assertEqual(code, expected)
            self.assertNotIn("diff", json.loads(plain))
            code, compared = self.run_cli(*args, "--diff", old)
            self.assertEqual(code, expected)
            payload = json.loads(compared)
            self.assertIn("blue-widget", payload.pop("diff")["changed"])
            self.assertEqual(payload, json.loads(plain))

    def test_baseline_file_errors_name_the_input(self):
        current = write_csv([base_row()])
        for old in [current + ".missing", write_csv([], header=["Title"])]:
            errors = io.StringIO()
            with redirect_stderr(errors):
                code, report = self.run_cli(current, "--diff", old)
            self.assertEqual((code, report), (2, ""))
            self.assertIn("--diff " + old, errors.getvalue())


class SummaryAndCliTest(unittest.TestCase):
    def test_summary_tables(self):
        other = base_row(Title="Red Gadget", Vendor="Globex",
                         **{"URL handle": "red-gadget", "SKU": "RG-1",
                            "Barcodes": "555555555555", "Price": "49.50",
                            "Compare-at price": "", "Cost per item": "20",
                            "Product image URL":
                                "https://cdn.example.com/r.jpg",
                            "Variant image URL":
                                "https://cdn.example.com/r.jpg"})
        auditor = audit([base_row(), variant_row(), other])
        summary = auditor.summary()
        self.assertEqual(summary["products"], 2)
        self.assertEqual(summary["variants"], 3)
        self.assertEqual(summary["largest_product"]["handle"],
                         "blue-widget")
        vendors = {e["name"]: e for e in summary["vendor_table"]}
        self.assertEqual(vendors["Acme"]["variants"], 2)
        self.assertEqual(vendors["Globex"]["products"], 1)
        price_by_vendor = {e["vendor"]: e
                           for e in summary["price_by_vendor"]}
        self.assertEqual(price_by_vendor["Globex"]["median"], "49.50")
        self.assertEqual(summary["coverage"]["sku"]["percent"], 100.0)
        self.assertEqual(summary["status_split"], {"active": 2})
        text = spd.render_text("x.csv", auditor)
        self.assertIn("Vendor table", text)
        self.assertIn("Price summary by vendor", text)
        self.assertIn("Coverage", text)

    def test_health_score_formula(self):
        auditor = audit([base_row(Price="$5")])
        summary = auditor.summary()
        self.assertEqual(summary["errors"], 1)
        # 1 data row: 100 - 100 x 1 / 1, floored at 0.
        self.assertEqual(summary["health_score"], 0)

    def test_json_output(self):
        path = write_csv([base_row(Price="$5")])
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            exit_code = spd.main([path, "--json"])
        self.assertEqual(exit_code, 1)
        payload = json.loads(buffer.getvalue())
        self.assertEqual(payload["summary"]["errors"], 1)
        self.assertEqual(payload["findings"][0]["code"], "invalid_price")
        self.assertIn("findings_by_code", payload)

    def test_csv_format_and_out_file(self):
        path = write_csv([base_row(Price="$5")])
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            spd.main([path, "--format", "csv"])
        lines = buffer.getvalue().strip().splitlines()
        self.assertEqual(lines[0],
                         "severity,code,row,handle,count,message,hint")
        self.assertIn("invalid_price", lines[1])
        out = path + ".report.txt"
        with redirect_stdout(io.StringIO()):
            spd.main([path, "--out", out])
        self.assertIn("Health score", Path(out).read_text())

    def test_fail_on_modes(self):
        dirty = write_csv([base_row(Price="$5")])
        with redirect_stdout(io.StringIO()):
            self.assertEqual(spd.main([dirty, "--fail-on", "never"]), 0)
            self.assertEqual(spd.main([dirty, "--fail-on", "warning"]), 1)
            self.assertEqual(spd.main([dirty, "--check"]), 1)
        clean = write_csv([base_row()])
        with redirect_stdout(io.StringIO()):
            self.assertEqual(spd.main([clean, "--strict"]), 0)

    def test_missing_file_exit_2(self):
        self.assertEqual(spd.main(["/nonexistent/nope.csv"]), 2)

    def test_classify_price_and_gtin_units(self):
        self.assertEqual(spd.classify_price("18,50")[0], "comma_decimal")
        self.assertEqual(spd.classify_price("1,098.90")[0],
                         "thousands_comma")
        self.assertTrue(spd.gtin_check_digit_ok("4006381333931"))
        self.assertFalse(spd.gtin_check_digit_ok("4006381333932"))


class FixModeTest(unittest.TestCase):
    def test_fix_sample_csv_safe_corrections_and_reaudit(self):
        sample = ROOT / "samples" / "sample.csv"
        before_bytes = sample.read_bytes()
        out = fixed_path_for(str(sample))
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            exit_code = spd.main([str(sample), "--fix", out])
        # The report and exit code still describe the input.
        self.assertEqual(exit_code, 1)
        text = buffer.getvalue()
        self.assertIn("Change log", text)
        self.assertIn(
            "Row 2, Inventory quantity: '12.00' -> '12'", text)
        self.assertIn("Row 3, Price: '18,50' -> '18.50'", text)
        self.assertIn("Row 2, Price: '$29.99' -> '29.99'", text)
        self.assertEqual(sample.read_bytes(), before_bytes)

        records = read_records(out)
        header = records[0]
        self.assertEqual(
            records[1][header.index("Inventory quantity")], "12")
        self.assertEqual(records[2][header.index("Price")], "18.50")
        self.assertEqual(records[1][header.index("Price")], "29.99")
        self.assertEqual(
            records[1][header.index("URL handle")], "bad handle")
        self.assertEqual(
            records[6][header.index("URL handle")], "zero-widget")

        before = spd.audit_file(sample)
        after = spd.audit_file(out)
        self.assertNotIn("invalid_price", codes(after))
        self.assertNotIn("invalid_inventory_qty", codes(after))
        # Fixing introduced no new findings.
        before_totals = finding_totals(before)
        for key, count in finding_totals(after).items():
            self.assertLessEqual(count, before_totals.get(key, 0), key)
        # Ambiguous problems are still reported, never guessed at.
        for code in ("duplicate_sku",
                     "scientific_notation_barcode_or_sku",
                     "missing_title_first_row"):
            self.assertIn(code, codes(after))

    def test_fix_clean_csv_identical_with_empty_log(self):
        sample = ROOT / "samples" / "clean.csv"
        out = fixed_path_for(str(sample))
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            exit_code = spd.main([str(sample), "--fix", out])
        self.assertEqual(exit_code, 0)
        self.assertIn("Change log", buffer.getvalue())
        self.assertIn("No changes.", buffer.getvalue())
        self.assertEqual(Path(out).read_bytes(),
                         sample.read_bytes())
        self.assertEqual(read_records(out), read_records(sample))
        after = spd.audit_file(out)
        self.assertEqual(after.summary()["errors"], 0)
        self.assertEqual(after.summary()["warnings"], 0)

    def test_fix_json_includes_change_log(self):
        sample = str(ROOT / "samples" / "sample.csv")
        out = fixed_path_for(sample)
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            exit_code = spd.main([sample, "--json", "--fix", out])
        self.assertEqual(exit_code, 1)
        payload = json.loads(buffer.getvalue())
        entries = payload["change_log"]
        self.assertIn({"row": 2, "column": "Price",
                       "before": "$29.99", "after": "29.99"}, entries)
        self.assertIn({"row": 3, "column": "Price",
                       "before": "18,50", "after": "18.50"}, entries)
        self.assertIn({"row": 2, "column": "Inventory quantity",
                       "before": "12.00", "after": "12"}, entries)
        for entry in entries:
            self.assertEqual(set(entry),
                             {"row", "column", "before", "after"})
        self.assertEqual(payload["fixed_file"], out)

    def test_fix_trims_lowercases_and_repairs_price_fields(self):
        path = write_csv([base_row(**{
            "URL handle": " BLUE-WIDGET ", "SKU": " BW-S ",
            "Price": "$18,50", "Compare-at price": "\u20ac30,00",
            "Cost per item": "\u00a38,00",
            "Inventory quantity": "40.00"})])
        out = fixed_path_for(path)
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            exit_code = spd.main([path, "--fix", out])
        self.assertEqual(exit_code, 1)
        records = read_records(out)
        header = records[0]

        def cell(name):
            return records[1][header.index(name)]

        self.assertEqual(cell("URL handle"), "blue-widget")
        self.assertEqual(cell("SKU"), "BW-S")
        self.assertEqual(cell("Price"), "18.50")
        self.assertEqual(cell("Compare-at price"), "30.00")
        self.assertEqual(cell("Cost per item"), "8.00")
        self.assertEqual(cell("Inventory quantity"), "40")
        self.assertIn("Row 2, URL handle: ' BLUE-WIDGET ' -> "
                      "'blue-widget'", buffer.getvalue())
        after = spd.audit_file(out)
        self.assertEqual(after.summary()["errors"], 0)
        self.assertEqual(after.summary()["warnings"], 0)

    def test_fix_leaves_ambiguous_values_untouched(self):
        overrides = {
            "Title": "", "Price": "1,098.90",
            "SKU": "7.89123E+12", "Barcodes": "7.89123E+12",
            "Compare-at price": "18,500", "Cost per item": "10.999",
            "Inventory quantity": "12.5",
        }
        path = write_csv([base_row(**overrides)])
        out = fixed_path_for(path)
        changes = spd.write_fixed_copy(path, out)
        self.assertEqual(changes, [])
        records = read_records(out)
        header = records[0]
        for name, expected in overrides.items():
            self.assertEqual(
                records[1][header.index(name)], expected, name)
        after = spd.audit_file(out)
        self.assertIn("missing_title_first_row", codes(after))
        self.assertIn("scientific_notation_barcode_or_sku",
                      codes(after))
        self.assertIn("invalid_price", codes(after))

    def test_fix_refuses_to_overwrite_input(self):
        sample = ROOT / "samples" / "clean.csv"
        before_bytes = sample.read_bytes()
        err = io.StringIO()
        with redirect_stderr(err):
            exit_code = spd.main([str(sample), "--fix", str(sample)])
        self.assertEqual(exit_code, 2)
        self.assertEqual(sample.read_bytes(), before_bytes)
        out = fixed_path_for(str(sample))
        Path(out).unlink(missing_ok=True)
        with redirect_stderr(err):
            exit_code = spd.main(
                [str(sample), "--fix", out, "--out", out])
        self.assertEqual(exit_code, 2)
        self.assertFalse(Path(out).exists())

    def test_fix_csv_format_logs_to_stderr(self):
        path = write_csv([base_row(Price="$5")])
        out = fixed_path_for(path)
        stdout_buffer = io.StringIO()
        stderr_buffer = io.StringIO()
        with redirect_stdout(stdout_buffer), \
                redirect_stderr(stderr_buffer):
            exit_code = spd.main(
                [path, "--format", "csv", "--fix", out])
        self.assertEqual(exit_code, 1)
        lines = stdout_buffer.getvalue().strip().splitlines()
        self.assertEqual(lines[0],
                         "severity,code,row,handle,count,message,hint")
        self.assertIn("invalid_price", lines[1])
        self.assertIn("Change log", stderr_buffer.getvalue())
        self.assertIn("'$5' -> '5'", stderr_buffer.getvalue())
        records = read_records(out)
        self.assertEqual(records[1][records[0].index("Price")], "5")


    def test_fix_sku_trims_only_singleton_stripped_groups(self):
        sample = ROOT / "samples" / "clean.csv"
        records = read_records(sample)
        sku_idx = records[0].index("SKU")
        before = [" 007", "007", "07\u00a0", " A7 ", "a7"]
        expected = [" 007", "007", "07", "A7", "a7"]

        target_rows = []
        for row_idx in range(1, len(records)):
            if records[row_idx][sku_idx].strip():
                target_rows.append(row_idx)
                if len(target_rows) == len(before):
                    break
        self.assertEqual(len(target_rows), len(before))
        for row_idx, sku in zip(target_rows, before):
            records[row_idx][sku_idx] = sku

        with tempfile.TemporaryDirectory() as tmp:
            src_csv = Path(tmp) / "input.csv"
            out1 = Path(tmp) / "fixed1.csv"
            out2 = Path(tmp) / "fixed2.csv"
            with src_csv.open("w", newline="", encoding="utf-8") as fh:
                csv.writer(fh).writerows(records)

            changes1 = spd.write_fixed_copy(src_csv, out1)
            fixed_records = read_records(out1)
            actual = [fixed_records[row_idx][sku_idx]
                      for row_idx in target_rows]
            self.assertEqual(actual, expected)
            self.assertEqual(len(changes1), 2)
            for change in changes1:
                self.assertEqual(change["column"], "SKU")
                self.assertNotIn("007", change["before"])
                self.assertNotIn("007", change["after"])

            changes2 = spd.write_fixed_copy(out1, out2)
            self.assertEqual(changes2, [])
            self.assertEqual(out2.read_bytes(), out1.read_bytes())


if __name__ == "__main__":
    unittest.main()
