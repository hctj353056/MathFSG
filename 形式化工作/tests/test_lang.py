import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from lang import run


class LanguageRegressionTests(unittest.TestCase):
    def test_meta_definitions_are_preserved(self):
        state = run(
            "定义 内容\n"
            "定义 写作 '内容'\n"
            "定义 断言{序号} 写作 '断言{序号} 内容'\n"
        )
        self.assertEqual(state.defines['写作'], '内容')
        self.assertEqual(state.defines['断言{序号}'], '断言{序号} 内容')

    def test_full_draft_is_registered_without_false_warnings(self):
        state = run((ROOT / '草稿').read_text(encoding='utf-8'))
        self.assertEqual(len(state.theorems), 21)
        self.assertEqual(len(state.formats), 10)
        self.assertEqual(len(state.logics), 1)
        self.assertEqual(len(state.symbols), 4)
        self.assertEqual(state.type_aliases['有序对'], '(表达式, 表达式)')
        self.assertEqual(state.assert_aliases['断言5'], '负数字')
        self.assertEqual(state.check_all(), [])

    def test_example_preserves_assertion_references(self):
        state = run((ROOT / 'lang/mathfsg.mfsg').read_text(encoding='utf-8'))
        self.assertEqual(state.assertion_refs, ['断言1', '断言2'])
        self.assertEqual(state.check_all(), [])

    def test_duplicate_symbol_is_reported(self):
        state = run(
            '{+}:自然数+自然数=自然数;\n'
            '{+}:整数+整数=整数;\n'
        )
        issues = state.check_all()
        self.assertIn('重复定义', {issue.type for issue in issues})

    def test_declared_type_is_not_an_undefined_reference(self):
        state = run('类型 自然数\n断言 存在 自然数\n')
        self.assertEqual(state.check_all(), [])

    def test_unknown_reference_is_still_reported(self):
        state = run('断言 存在 未知名称\n')
        self.assertIn('未定义引用', {issue.type for issue in state.check_all()})

    def test_unknown_statement_is_rejected(self):
        with self.assertRaises(SyntaxError):
            run('这是未登记的语句\n')

    def test_unknown_character_is_rejected(self):
        with self.assertRaises(SyntaxError):
            run('定义 内容 @\n')

    def test_unclosed_string_is_rejected(self):
        with self.assertRaises(SyntaxError):
            run("定义 写作 '内容\n")

    def test_missing_assertion_reference_is_reported(self):
        state = run('断言9\n')
        self.assertIn('未定义断言引用', {issue.type for issue in state.check_all()})

    def test_notation_templates_are_not_value_cycles(self):
        state = run("定义 甲 写作 '乙'\n定义 乙 写作 '甲'\n")
        self.assertNotIn('循环定义', {issue.type for issue in state.check_all()})

    def test_real_definition_cycle_is_reported(self):
        state = run('定义 甲\n定义 乙\n')
        state.defines['甲'] = '乙'
        state.defines['乙'] = '甲'
        self.assertIn('循环定义', {issue.type for issue in state.check_all()})

    def test_public_run_and_eval_api(self):
        state = run('定义 内容\n')
        self.assertEqual(state.eval('0'), 0)
        self.assertEqual(state.eval('2'), 2)
        self.assertEqual(state.eval('未知'), '未知')


if __name__ == '__main__':
    unittest.main()
