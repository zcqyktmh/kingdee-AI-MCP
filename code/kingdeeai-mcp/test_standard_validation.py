import unittest
from kingdeeai_standard_validation import validate_required

class StandardValidationTests(unittest.TestCase):
    def test_root_and_data_levels(self):
        doc = '## 请求体参数\n| pageSize | Integer | 是 | 分页 | 0 | 10 |\n| code | String | 是 | 编码 | 1 | X |\n## 返回参数'
        validate_required(doc, {'pageSize': 5, 'data': {'code': 'X'}})
        with self.assertRaisesRegex(ValueError, 'pageSize'):
            validate_required(doc, {'data': {'pageSize': 5, 'code': 'X'}})
        with self.assertRaisesRegex(ValueError, 'code'):
            validate_required(doc, {'pageSize': 5, 'data': {}})

    def test_array_items_validate_each_record(self):
        doc = '## 请求体参数\n| name | String | 是 | 名称 | 1 | X |\n## 返回参数'
        validate_required(doc, {'data': [{'name': 'A'}, {'name': 'B'}]})
        with self.assertRaisesRegex(ValueError, 'name'):
            validate_required(doc, {'data': [{'name': 'A'}, {}]})

    def test_no_payload_for_required(self):
        with self.assertRaises(ValueError):
            validate_required('## 请求体参数\n| pageSize | Integer | 是 | 分页 | 0 | 10 |', None)

    def test_seven_column_table_uses_required_not_multi_value(self):
        doc = '## 请求体参数\n| 参数名称 | 参数类型 | 多值 | 必填 | 说明 | 层级 | 示例 |\n| materials | List | 是 | 否 | 测试 | 1 | - |\n| required | String | 否 | 是 | 测试 | 1 | - |\n## 返回参数'
        validate_required(doc, {'data': {'required': 'x'}})
        with self.assertRaisesRegex(ValueError, 'required'):
            validate_required(doc, {'data': {}})

if __name__ == '__main__': unittest.main()
