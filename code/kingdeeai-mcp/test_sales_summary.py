import unittest

from kingdeeai_sales_summary import filter_material_rows, merge_stages, sum_sales_rows

ORDERS = [
    {
        "billno": "XSDD-1",
        "bizdate": "2026-11-20 00:00:00",
        "customer_number": "CUS-1",
        "customer_name": "客户一",
        "billentry": [
            {"material_number": "M1", "material_name": "成品一", "qty": 10, "amount": 1000, "amountandtax": 1130},
            {"material_number": "M2", "material_name": "成品二", "qty": 5, "amount": 500, "amountandtax": 565},
        ],
    },
    {
        "billno": "XSDD-2",
        "bizdate": "2026-12-01 00:00:00",
        "customer_number": "CUS-2",
        "customer_name": "客户二",
        "billentry": [{"material_number": "M1", "material_name": "成品一", "qty": 4, "amount": 400, "amountandtax": 452}],
    },
]

OUTBOUNDS = [
    {
        "billno": "XSCK-1",
        "biztime": "2026-11-21 00:00:00",
        "customer_number": "CUS-1",
        "customer_name": "客户一",
        "billentry": [{"material_number": "M1", "material_name": "成品一", "qty": 7, "amount": 700, "amountandtax": 791}],
    }
]


class SalesSummaryTests(unittest.TestCase):
    def test_customer_grouping_and_unshipped(self):
        orders = sum_sales_rows(ORDERS, "customer")
        outbounds = sum_sales_rows(OUTBOUNDS, "customer")
        rows, totals = merge_stages(orders, outbounds)
        by_key = {row["key"]: row for row in rows}
        self.assertEqual(by_key["CUS-1"]["order_qty"], 15.0)
        self.assertEqual(by_key["CUS-1"]["order_amount_with_tax"], 1695.0)
        self.assertEqual(by_key["CUS-1"]["outbound_qty"], 7.0)
        self.assertEqual(by_key["CUS-1"]["period_order_minus_outbound_qty"], 8.0)
        self.assertEqual(by_key["CUS-2"]["outbound_qty"], 0.0)
        self.assertEqual(totals["order_qty"], 19.0)
        self.assertEqual(totals["outbound_qty"], 7.0)

    def test_material_grouping_sums_entries(self):
        orders = sum_sales_rows(ORDERS, "material")
        self.assertEqual(orders["M1"]["qty"], 14.0)
        self.assertEqual(orders["M1"]["amount_with_tax"], 1582.0)
        self.assertEqual(orders["M2"]["qty"], 5.0)

    def test_customer_material_grouping(self):
        orders = sum_sales_rows(ORDERS, "customer_material")
        self.assertEqual(set(orders), {"CUS-1|M1", "CUS-1|M2", "CUS-2|M1"})
        self.assertEqual(orders["CUS-1|M2"]["label"], "客户一 / 成品二")

    def test_month_and_day_grouping(self):
        self.assertEqual(set(sum_sales_rows(ORDERS, "month")), {"2026-11", "2026-12"})
        self.assertEqual(set(sum_sales_rows(ORDERS, "day")), {"2026-11-20", "2026-12-01"})

    def test_none_grouping_and_empty_stage(self):
        orders = sum_sales_rows(ORDERS, "none")
        rows, totals = merge_stages(orders, {})
        self.assertEqual(rows[0]["key"], "ALL")
        self.assertEqual(rows[0]["order_qty"], 19.0)
        self.assertEqual(totals["outbound_qty"], 0.0)

    def test_outbound_only_bucket(self):
        rows, _ = merge_stages(sum_sales_rows([], "customer"), sum_sales_rows(OUTBOUNDS, "customer"))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["key"], "CUS-1")
        self.assertEqual(rows[0]["period_order_minus_outbound_qty"], -7.0)

    def test_units_are_collected(self):
        rows = [{
            "billno": "B1", "bizdate": "2026-11-20",
            "customer_number": "C1", "customer_name": "客户一",
            "billentry": [{"material_number": "M1", "qty": 1, "unit_number": "kg"}],
        }]
        buckets = sum_sales_rows(rows, "customer")
        self.assertEqual(buckets["C1"]["units"], {"kg"})
        merged, totals = merge_stages(buckets, {})
        self.assertEqual(merged[0]["units"], ["kg"])
        self.assertFalse(totals["mixed_units"])

    def test_mixed_units_flagged(self):
        rows = [
            {"billno": "B1", "bizdate": "2026-11-20", "customer_number": "C1", "customer_name": "客户一",
             "billentry": [{"material_number": "M1", "qty": 1, "unit_number": "kg"},
                           {"material_number": "M2", "qty": 2, "unit_number": "pcs"}]},
        ]
        _, totals = merge_stages(sum_sales_rows(rows, "customer"), {})
        self.assertTrue(totals["mixed_units"])
        self.assertEqual(totals["units"], ["kg", "pcs"])

    def test_material_filter_keeps_only_matching_entries_without_mutating_input(self):
        filtered = filter_material_rows(ORDERS, ["M1"], "订单")
        self.assertEqual([entry["material_number"] for entry in filtered[0]["billentry"]], ["M1"])
        self.assertEqual(len(ORDERS[0]["billentry"]), 2)
        self.assertEqual(set(sum_sales_rows(filtered, "material")), {"M1"})

    def test_material_filter_rejects_missing_details_or_codes(self):
        for row in ({"billentry": []}, {"billentry": [{"qty": 1}]}):
            with self.subTest(row=row), self.assertRaises(ValueError):
                filter_material_rows([row], ["M1"], "出库")

    def test_invalid_group_by(self):
        with self.assertRaises(ValueError):
            sum_sales_rows(ORDERS, "warehouse")


if __name__ == "__main__":
    unittest.main()
