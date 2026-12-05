"""MathFSG 静态检查器。

本模块检查引用、重复定义、签名结果类型、循环定义和部分封闭性。
它不构造模型，不验证语义满足关系，也不进行定理证明。
"""

from dataclasses import dataclass
import re
from typing import List


@dataclass
class Vulnerability:
    type: str
    description: str
    location: str
    details: str


class ModelChecker:
    """保留旧类名以兼容 API；实际职责是静态启发式检查。"""

    ALLOWED_WORDS = {
        '存在', '且', '或', '写作', '任意', '满足', '若', '则',
        '减', '加', '乘', '除', '定理', '断言', '格式', '逻辑', '类型', '时', '是',
    }
    IGNORED_CHARS = set('(),;:{}[]()=+-*/<>≤≥→')

    def __init__(self, system):
        self.system = system
        self.vulnerabilities = []

    def check_all(self) -> List[Vulnerability]:
        self.vulnerabilities = []
        self.check_symbol_consistency()
        self.check_assertion_refs()
        self.check_undefined_refs()
        self.check_type_conflicts()
        self.check_circular_defines()
        self.check_closure()
        return self.vulnerabilities

    def _known_words(self):
        return (
            set(self.system.defines)
            | set(self.system.objects)
            | set(self.system.types)
            | set(self.system.symbols)
            | set(self.system.formats)
            | set(self.system.logics)
            | self.ALLOWED_WORDS
        )

    @classmethod
    def _covered(cls, word, known):
        """检查一个复合词是否能由已知名称、变量和标点完整覆盖。"""
        if not word:
            return True
        if re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', word):
            return True  # 当前把 ASCII 标识符视为局部变量或运算符名称。
        candidates = sorted((item for item in known if item), key=len, reverse=True)
        index = 0
        while index < len(word):
            ch = word[index]
            if ch in cls.IGNORED_CHARS or ch.isdigit():
                index += 1
                continue
            for candidate in candidates:
                if word.startswith(candidate, index):
                    index += len(candidate)
                    break
            else:
                return False
        return True

    @staticmethod
    def _values(value):
        if isinstance(value, list):
            return [str(getattr(token, 'value', token)) for token in value]
        return str(value).split()

    def _report_unknown(self, word, known, location, subject):
        if not self._covered(word, known):
            self.vulnerabilities.append(Vulnerability(
                type='未定义引用',
                description=f"{subject} 引用了未定义的 {word!r}",
                location=location,
                details='该名称不能由类型、定义、对象、符号或允许的关键字解释',
            ))

    def check_undefined_refs(self):
        known = self._known_words()
        for name, value in self.system.defines.items():
            if isinstance(value, str):
                for word in value.split():
                    self._report_unknown(word, known, f'定义 {name}', repr(name))

        groups = [
            ('断言', self.system.asserts),
            ('定理', self.system.theorems),
            ('格式', self.system.formats),
            ('逻辑', self.system.logics),
            ('符号', self.system.symbols),
        ]
        for group_name, table in groups:
            for name, value in table.items():
                for word in self._values(value):
                    self._report_unknown(
                        word, known, f'{group_name} {name}', f'{group_name} {name!r}'
                    )

    def check_assertion_refs(self):
        for ref in self.system.assertion_refs:
            if ref not in self.system.asserts:
                self.vulnerabilities.append(Vulnerability(
                    type='未定义断言引用',
                    description=f'引用了不存在的 {ref}',
                    location=f'断言引用 {ref}',
                    details='引用必须在当前系统中有对应断言',
                ))

    def check_symbol_consistency(self):
        for issue in self.system.issues:
            self.vulnerabilities.append(Vulnerability(
                type=issue['type'],
                description=issue['message'],
                location=f"{issue['kind']} {issue['name']}，第 {issue['line']} 行",
                details='重复定义已保留最后一份内容，但必须在合并前确认语义',
            ))

    def check_type_conflicts(self):
        known_results = set(self.system.types) | set(self.system.defines)
        for group_name, table in (
            ('符号', self.system.symbols),
            ('格式', self.system.formats),
        ):
            for name, value in table.items():
                values = self._values(value)
                if '=' not in values:
                    continue
                result = values[-1].strip('(),;:')
                if result not in known_results:
                    self.vulnerabilities.append(Vulnerability(
                        type='未知结果类型',
                        description=f"{group_name} {name!r} 的结果类型 {result!r} 未声明",
                        location=f'{group_name} {name}',
                        details='等号后的结果类型必须来自类型表或已有内容定义',
                    ))

    def check_circular_defines(self):
        graph = {}
        for name, value in self.system.defines.items():
            # 带 {参数} 的名称是模板声明，不按普通替换定义分析循环。
            if (
                ('{' in name and '}' in name)
                or name in self.system.meta_defines
                or not isinstance(value, str)
            ):
                graph[name] = set()
                continue
            graph[name] = {
                word for word in value.split() if word in self.system.defines
            }

        state = {}
        stack = []
        cycles = set()

        def dfs(node):
            if state.get(node) == 1:
                start = stack.index(node)
                cycle = stack[start:] + [node]
                cycles.add(tuple(cycle))
                return
            if state.get(node) == 2:
                return
            state[node] = 1
            stack.append(node)
            for dependency in graph.get(node, set()):
                dfs(dependency)
            stack.pop()
            state[node] = 2

        for name in graph:
            dfs(name)
        for cycle in sorted(cycles):
            self.vulnerabilities.append(Vulnerability(
                type='循环定义',
                description='发现循环依赖: ' + ' → '.join(cycle),
                location='定义依赖图',
                details='循环定义需要显式递归依据，不能按普通替换定义处理',
            ))

    def check_closure(self):
        minus = self.system.symbols.get('-', [])
        if minus and '负数' not in self.system.types and '负数' not in self.system.defines:
            self.vulnerabilities.append(Vulnerability(
                type='运算不封闭',
                description='定义了减法但没有负数类型',
                location='符号 -',
                details='自然数减法可能超出自然数范围',
            ))

    def report(self):
        if not self.vulnerabilities:
            print('✓ 已实现的静态检查未发现问题')
            return
        print(f'✗ 发现 {len(self.vulnerabilities)} 个静态问题:\n')
        for vulnerability in self.vulnerabilities:
            print(f"【{vulnerability.type}】{vulnerability.description}")
            print(f"  位置: {vulnerability.location}")


def check_system(system) -> List[Vulnerability]:
    return ModelChecker(system).check_all()
