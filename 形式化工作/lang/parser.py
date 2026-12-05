"""MathFSG 形式系统语言的词法与语法解析。"""

import re


class TokenType:
    DEFINED = '定义'
    TYPE = '类型'
    ASSERT = '断言'
    LBRACE = '{'
    RBRACE = '}'
    LBRACKET = '['
    RBRACKET = ']'
    LPAREN = '('
    RPAREN = ')'
    QUOTE = "'"
    COLON = ':'
    SEMICOLON = ';'
    COMMA = '逗号'
    EQUAL = '='
    LT = '<'
    GT = '>'
    LE = '≤'
    GE = '≥'
    PLUS = '+'
    MINUS = '-'
    STAR = '*'
    SLASH = '/'
    NUMBER = '数字'
    IDENT = '标识符'
    STRING = '字符串'
    COMMENT = '注释'
    NEWLINE = '换行'
    EOF = '文件结束'


class Token:
    def __init__(self, type_, value, line=0, col=0):
        self.type = type_
        self.value = value
        self.line = line
        self.col = col

    def __repr__(self):
        return f"Token({self.type}, {self.value!r})"


class Lexer:
    """把源码转换为带位置信息的 Token；未知字符不再静默跳过。"""

    def __init__(self, source):
        self.source = source
        self.pos = 0
        self.line = 1
        self.col = 1

    def peek(self, offset=0):
        index = self.pos + offset
        return self.source[index] if index < len(self.source) else ''

    def advance(self):
        ch = self.peek()
        if not ch:
            return ''
        self.pos += 1
        if ch == '\n':
            self.line += 1
            self.col = 1
        else:
            self.col += 1
        return ch

    def error(self, message):
        raise SyntaxError(f"{message} at line {self.line}, col {self.col}")

    def tokenize(self):
        tokens = []
        while self.pos < len(self.source):
            ch = self.peek()
            line, col = self.line, self.col

            if ch in ' \t\r':
                self.advance()
                continue

            if ch == '#':
                start = self.pos
                while self.peek() and self.peek() != '\n':
                    self.advance()
                tokens.append(Token(TokenType.COMMENT, self.source[start:self.pos], line, col))
                continue

            if ch == '\n':
                self.advance()
                tokens.append(Token(TokenType.NEWLINE, '\n', line, col))
                continue

            if ch == '{':
                end = self.source.find('}', self.pos + 1)
                newline = self.source.find('\n', self.pos + 1)
                if end == -1 or (newline != -1 and newline < end):
                    self.error("符号形式的 '{' 缺少匹配的 '}'")
                self.advance()
                value = ''
                while self.peek() and self.peek() != '}':
                    value += self.advance()
                self.advance()
                tokens.append(Token(TokenType.LBRACE, value, line, col))
                tokens.append(Token(TokenType.RBRACE, '}', self.line, self.col - 1))
                continue

            single = {
                '}': TokenType.RBRACE,
                '[': TokenType.LBRACKET,
                ']': TokenType.RBRACKET,
                '(': TokenType.LPAREN,
                ')': TokenType.RPAREN,
                '=': TokenType.EQUAL,
                '<': TokenType.LT,
                '>': TokenType.GT,
                '≤': TokenType.LE,
                '≥': TokenType.GE,
                '+': TokenType.PLUS,
                '-': TokenType.MINUS,
                '*': TokenType.STAR,
                '/': TokenType.SLASH,
                ':': TokenType.COLON,
                ';': TokenType.SEMICOLON,
                ',': TokenType.COMMA,
            }
            if ch in single:
                self.advance()
                tokens.append(Token(single[ch], ch, line, col))
                continue

            if ch == "'":
                self.advance()
                value = ''
                while self.peek() and self.peek() not in {"'", '\n'}:
                    value += self.advance()
                if self.peek() != "'":
                    self.error("字符串缺少结束引号")
                self.advance()
                tokens.append(Token(TokenType.STRING, value, line, col))
                continue

            if ch.isdigit():
                value = ''
                while self.peek() and (
                    self.peek().isdigit() or self.peek() in 'abcdefxABCDEF'
                ):
                    value += self.advance()
                tokens.append(Token(TokenType.NUMBER, value, line, col))
                continue

            if ch.isalpha() or '\u4e00' <= ch <= '\u9fff' or ch == '_':
                value = ''
                while self.peek() and (
                    self.peek().isalnum()
                    or self.peek() == '_'
                    or '\u4e00' <= self.peek() <= '\u9fff'
                ):
                    value += self.advance()
                if self.peek() == '{':
                    end = self.source.find('}', self.pos + 1)
                    newline = self.source.find('\n', self.pos + 1)
                    if end == -1 or (newline != -1 and newline < end):
                        self.error("标识符中的 '{' 缺少匹配的 '}'")
                    while self.peek() and self.peek() != '}':
                        value += self.advance()
                    if self.peek() == '}':
                        value += self.advance()
                tokens.append(Token(TokenType.IDENT, value, line, col))
                continue

            self.error(f"无法识别的字符 {ch!r}")

        tokens.append(Token(TokenType.EOF, '', self.line, self.col))
        return tokens


class Parser:
    """解析当前 MathFSG 声明语法，并保留重复定义等问题供检查器报告。"""

    def __init__(self, tokens):
        self.tokens = tokens
        self.pos = 0
        self.ast = {
            'defines': {},
            'meta_defines': [],
            'types': {},
            'type_aliases': {},
            'asserts': {},
            'assert_aliases': {},
            'assertion_refs': [],
            'symbols': {},
            'formats': {},
            'logics': {},
            'theorems': {},
            'issues': [],
        }

    def peek(self):
        return self.tokens[self.pos] if self.pos < len(self.tokens) else self.tokens[-1]

    def advance(self):
        token = self.peek()
        self.pos += 1
        return token

    def expect(self, type_):
        token = self.peek()
        if token.type != type_ and token.value != type_:
            self.error(f"期望 {type_}, 得到 {token.type}({token.value!r})", token)
        return self.advance()

    @staticmethod
    def error(message, token=None):
        if token is None:
            raise SyntaxError(message)
        raise SyntaxError(f"{message} at line {token.line}, col {token.col}")

    def parse(self):
        while self.peek().type != TokenType.EOF:
            token = self.peek()
            if token.type in {TokenType.COMMENT, TokenType.NEWLINE}:
                self.advance()
                continue
            if token.value == '定义':
                self._parse_define()
            elif token.value == '类型':
                self._parse_type()
            elif token.value == '断言':
                self._parse_assert()
            elif re.fullmatch(r'断言\d+', token.value or ''):
                self._parse_assert_reference()
            elif token.value == '定理':
                self._parse_theorem()
            elif token.type == TokenType.LBRACE:
                self._parse_symbol()
            elif self._is_prefixed(token, '格式'):
                self._parse_prefixed('formats', '格式')
            elif self._is_prefixed(token, '逻辑'):
                self._parse_prefixed('logics', '逻辑')
            else:
                self.error(f"无法识别的语句 {token.value!r}", token)
        return self.ast

    @staticmethod
    def _is_prefixed(token, prefix):
        return (
            token.type == TokenType.IDENT
            and token.value.startswith(prefix + '{')
            and token.value.endswith('}')
        )

    def _parse_define(self):
        start = self.expect('定义')
        if self.peek().type in {TokenType.NEWLINE, TokenType.EOF}:
            self.error("定义缺少名称", start)

        # 《草稿》使用“定义 写作 '内容'”定义写作本身。
        if self.peek().value == '写作':
            self.advance()
            value = self.expect(TokenType.STRING).value
            self._record(self.ast['defines'], '写作', value, start, '定义')
            self.ast['meta_defines'].append('写作')
            self._finish_statement()
            return

        name_token = self.advance()
        if name_token.type != TokenType.IDENT:
            self.error("定义名称必须是标识符", name_token)
        value = None
        if self.peek().value == '写作':
            self.advance()
            value = self.expect(TokenType.STRING).value
            self.ast['meta_defines'].append(name_token.value)
        self._record(self.ast['defines'], name_token.value, value, start, '定义')
        self._finish_statement()

    def _parse_type(self):
        start = self.expect('类型')
        names = []
        while self.peek().type == TokenType.IDENT and self.peek().value != '写作':
            token = self.advance()
            names.append(token.value)
            self.ast['types'][token.value] = token.value
        if not names:
            self.error("类型声明至少需要一个名称", start)
        if self.peek().value == '写作':
            if len(names) != 1:
                self.error("带写作定义的类型声明只能有一个名称", start)
            self.advance()
            self.ast['type_aliases'][names[0]] = self.expect(TokenType.STRING).value
        self._finish_statement()

    def _parse_assert(self):
        start = self.expect('断言')
        if re.fullmatch(r'断言\d+', self.peek().value or ''):
            name = self.advance().value
        else:
            name = self._next_name(self.ast['asserts'], '断言')
        content = self._collect_content()
        if not content:
            self.error("断言内容不能为空", start)
        self._record(self.ast['asserts'], name, content, start, '断言')
        alias = self._finish_statement(allow_alias=True)
        if alias is not None:
            self.ast['assert_aliases'][name] = alias

    def _parse_assert_reference(self):
        token = self.advance()
        self.ast['assertion_refs'].append(token.value)
        self._finish_statement()

    def _parse_theorem(self):
        start = self.expect('定理')
        content = self._collect_content()
        if not content:
            self.error("定理内容不能为空", start)
        name = self._next_name(self.ast['theorems'], '定理')
        self._record(self.ast['theorems'], name, content, start, '定理')
        self._finish_statement()

    def _parse_symbol(self):
        start = self.expect(TokenType.LBRACE)
        symbol = start.value
        if self.peek().type == TokenType.RBRACE:
            self.advance()
        self.expect(TokenType.COLON)
        content = self._collect_content()
        if not content:
            self.error("符号形式不能为空", start)
        self._record(self.ast['symbols'], symbol, content, start, '符号')
        self._finish_statement()

    def _parse_prefixed(self, target, prefix):
        start = self.advance()
        name = start.value[len(prefix) + 1:-1]
        if not name:
            self.error(f"{prefix}名称不能为空", start)
        self.expect(TokenType.COLON)
        content = self._collect_content()
        if not content:
            self.error(f"{prefix}内容不能为空", start)
        self._record(self.ast[target], name, content, start, prefix)
        self._finish_statement()

    def _collect_content(self):
        content = []
        stop = {TokenType.NEWLINE, TokenType.EOF, TokenType.SEMICOLON, TokenType.COMMENT}
        while self.peek().type not in stop:
            content.append(self.advance())
        return content

    def _finish_statement(self, allow_alias=False):
        alias = None
        if self.peek().type == TokenType.SEMICOLON:
            self.advance()
            if allow_alias and self.peek().value == '写作':
                self.advance()
                alias = self.expect(TokenType.STRING).value
        if self.peek().type == TokenType.COMMENT:
            self.advance()
        if self.peek().type == TokenType.NEWLINE:
            self.advance()
        elif self.peek().type != TokenType.EOF:
            self.error(f"语句结束后出现多余内容 {self.peek().value!r}", self.peek())
        return alias

    def _record(self, table, name, value, token, kind):
        if name in table:
            self.ast['issues'].append({
                'type': '重复定义',
                'kind': kind,
                'name': name,
                'line': token.line,
                'message': f"{kind} {name!r} 被重复定义",
            })
        table[name] = value

    @staticmethod
    def _next_name(table, prefix):
        index = len(table) + 1
        while f'{prefix}{index}' in table:
            index += 1
        return f'{prefix}{index}'


def parse(source):
    """解析 MathFSG 源码并返回完整 AST。"""
    return Parser(Lexer(source).tokenize()).parse()
