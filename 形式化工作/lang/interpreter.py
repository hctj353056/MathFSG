"""MathFSG 形式系统语言的装载、状态展示与静态检查入口。"""

from .model_checker import ModelChecker
from .parser import parse


class MathFSG:
    """保存一份 MathFSG 源码解析后的完整状态。"""

    def __init__(self):
        self.defines = {}
        self.meta_defines = set()
        self.types = set()
        self.type_aliases = {}
        self.asserts = {}
        self.assert_aliases = {}
        self.assertion_refs = []
        self.symbols = {}
        self.formats = {}
        self.logics = {}
        self.theorems = {}
        self.issues = []
        self.objects = {}
        self.model_checker = ModelChecker(self)
        self._init_builtins()

    def _init_builtins(self):
        self.defines['内容'] = None
        self.defines['单位零'] = '0'
        self.defines['单位一'] = '1'
        self.defines['间隙'] = '单位一 减 单位零'
        self.types.update(['符号', '自然数', '整数', '负数', '布尔'])
        self.objects['0'] = 0
        self.objects['1'] = 1

    def load(self, source):
        ast = parse(source)
        self.defines.update(ast['defines'])
        self.meta_defines.update(ast['meta_defines'])
        self.types.update(ast['types'])
        self.type_aliases.update(ast['type_aliases'])
        self.asserts.update(ast['asserts'])
        self.assert_aliases.update(ast['assert_aliases'])
        self.assertion_refs.extend(ast['assertion_refs'])
        self.symbols.update(ast['symbols'])
        self.formats.update(ast['formats'])
        self.logics.update(ast['logics'])
        self.theorems.update(ast['theorems'])
        self.issues.extend(ast['issues'])
        return self

    def eval(self, expr):
        """只对已登记对象、定义和整数字面量求值；不进行定理证明。"""
        if isinstance(expr, list):
            result = None
            for item in expr:
                result = self.eval(item)
            return result
        if isinstance(expr, str):
            if expr in self.objects:
                return self.objects[expr]
            if expr in self.defines:
                return self.defines[expr]
            try:
                return int(expr)
            except ValueError:
                return expr
        return expr

    @staticmethod
    def _format_tokens(value):
        if isinstance(value, list):
            return ' '.join(str(getattr(token, 'value', token)) for token in value)
        return str(value)

    def _print_table(self, title, table, braces=False):
        print(f"{title}:")
        for name, value in table.items():
            display = f"{{{name}}}" if braces else name
            if value is None:
                print(f"  {display}")
            else:
                print(f"  {display}: {self._format_tokens(value)}")

    def info(self):
        print("=== MathFSG 当前状态 ===\n")
        self._print_table("定义", self.defines)
        print()
        print("类型:")
        for name in sorted(self.types):
            print(f"  {name}")
        if self.type_aliases:
            print("类型写作定义:")
            for name, alias in self.type_aliases.items():
                print(f"  {name}: {alias}")
        print()
        self._print_table("断言", self.asserts)
        if self.assert_aliases:
            print("断言别名:")
            for name, alias in self.assert_aliases.items():
                print(f"  {name}: {alias}")
        if self.assertion_refs:
            print("断言引用: " + ', '.join(self.assertion_refs))
        print()
        self._print_table("格式", self.formats, braces=True)
        print()
        self._print_table("逻辑", self.logics, braces=True)
        print()
        self._print_table("符号形式", self.symbols, braces=True)
        print()
        self._print_table("定理文本", self.theorems)

    def check_all(self):
        """运行已实现的静态检查，不代表模型语义验证或定理证明。"""
        self.model_checker = ModelChecker(self)
        return self.model_checker.check_all()

    def report_vulnerabilities(self):
        vulnerabilities = self.check_all()
        if not vulnerabilities:
            print("✓ 已实现的静态检查未发现问题")
            return

        print(f"✗ 发现 {len(vulnerabilities)} 个静态问题:\n")
        by_type = {}
        for vulnerability in vulnerabilities:
            by_type.setdefault(vulnerability.type, []).append(vulnerability)
        for issue_type, issues in by_type.items():
            print(f"【{issue_type}】({len(issues)}个)")
            for issue in issues:
                print(f"  • {issue.description}")
                print(f"    位置: {issue.location}")
            print()


def run(source):
    """解析源码并返回可查询、可静态检查的 MathFSG 状态。"""
    return MathFSG().load(source)
