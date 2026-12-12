from unittest import TestCase, main
from kingdeeai_standard_validation import validate_required

COLUMNS = "| 参数名称 | 参数类型 | 多值 | 必填 | 说明 | 层级 | 示例 |"
def doc(*rows):
    return "\n".join(("## 请求体参数", COLUMNS, *rows, "## 返回参数"))
BATCH = doc("| data | List<DocumentDTO> | 是 | 是 | 文档数组 | 1 | - |")
QUERY = doc("| ids | Array<Long> | 是 | 是 | 版本号 | 1 | - |",
            "| pageSize | Integer | 否 | 是 | 页大小 | 0 | 10 |")
FLAT = doc("| materialList | List<Row> | 是 | 是 | 物料 | 1 | - |")

class StandardValidation(TestCase):
    def test_batch_data_is_not_searched_inside_its_items(self):
        validate_required(BATCH, {"data": [{"name": "test only"}]})
    def test_required_batch_data_stays_required(self):
        for body in ({}, {"data": None}, {"data": []}, {"data": "bad"}, {"data": {"name":"wrong"}}):
            with self.subTest(body=body), self.assertRaises(ValueError):
                validate_required(BATCH, body)
    def test_nested_query_still_checks_inner_ids(self):
        validate_required(QUERY, {"data": {"ids": ["1"]}, "pageSize": 10})
        with self.assertRaises(ValueError):
            validate_required(QUERY, {"data": {}, "pageSize": 10})
        with self.assertRaises(ValueError):
            validate_required(QUERY, {"data": {"ids": ["1"]}})
    def test_flat_material_list_unchanged(self):
        validate_required(FLAT, {"materialList": [{"number":"TEST"}]})
        with self.assertRaises(ValueError):
            validate_required(FLAT, {"other": 1})

if __name__ == "__main__":
    main()
