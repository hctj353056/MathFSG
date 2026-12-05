# MathFSG 形式化工作

> MathFSG 的语言、静态检查、汇编编码与回归测试。

## 当前能力

- 解析并登记定义、记法模板、类型、断言、断言引用、格式、逻辑、符号形式和定理文本；
- 对未定义引用、重复定义、未知结果类型、无效断言引用、普通定义循环和部分封闭性问题进行静态检查；
- 对未知字符、未知语句、缺失引号和缺失内容给出带位置的语法错误；
- 编码经过回归验证的 x86-64 寄存器与立即数指令子集。

**当前边界：**定理文本登记不等于定理证明，`ModelChecker` 保留旧类名但执行静态启发式检查，不构造模型或验证语义满足关系。汇编器尚不支持内存寻址和标签重定位；这些情况会明确拒绝，不会输出未经验证的字节。

## 快速开始

需要 Python 3.10 或更高版本。当前代码和测试只使用标准库，以下命令以 `形式化工作/` 为工作目录。

### 运行语言示例

```bash
python3 demo.py
```

### 使用真实 Python API

```python
from lang import run

source = """
定义 内容
类型 自然数
断言 存在 自然数
定理 任意 自然数 a, 内容 a+0 = a
"""

system = run(source)
print(system.eval("0"))          # 0
print(len(system.theorems))      # 1
print(system.check_all())        # []
```

`run()` 返回 `MathFSG` 状态对象。可读取 `defines`、`types`、`asserts`、`formats`、`logics`、`symbols` 和 `theorems`，也可调用 `check_all()` 获取静态问题列表。

### 使用汇编子集

```python
from asm import assemble

code = assemble("mov rax, rbx\nadd rax, rbx")
print(code.hex())  # 4889d84801d8
```

## 项目结构

以下结构以 `形式化工作/` 为根：

```text
形式化工作/
├── asm/
│   ├── __init__.py
│   ├── config.json
│   ├── encoder.py
│   ├── parser.py
│   └── tokenizer.py
├── lang/
│   ├── __init__.py
│   ├── parser.py
│   ├── interpreter.py
│   ├── model_checker.py
│   └── mathfsg.mfsg
├── tests/
│   ├── test_asm.py
│   └── test_lang.py
├── demo.py
├── 草稿
├── README.md
├── README_en.md
└── LICENSE
```

## 模块说明

### 语言层 `lang/`

| 模块 | 职责 |
|------|------|
| `parser.py` | 词法、语法、完整语句登记和重复定义记录 |
| `interpreter.py` | 状态装载、查询、有限求值和静态检查入口 |
| `model_checker.py` | 引用、重复定义、结果类型、循环和封闭性静态检查 |

`定义 甲 写作 '...'` 被视为记法模板，不与普通值定义混作循环依赖分析。`定理 ...` 当前只登记文本，不表示系统已经给出证明。

### 汇编层 `asm/`

| 模块 | 职责 |
|------|------|
| `config.json` | 指令和中英文寄存器配置 |
| `tokenizer.py` | 词法分析 |
| `parser.py` | 操作数解析及未实现标签的拒绝 |
| `encoder.py` | 已验证指令子集的编码和拒绝范围 |

回归测试覆盖 `MOV`、`ADD`、`SUB`、`CMP`、`AND`、`OR`、`XOR`、`TEST`、`PUSH`、`POP`、`NOT`、`NEG`、`INC`、`DEC` 等指令的已支持形式。其他指令或寻址形式必须显式报错。

## 验证

```bash
python3 -m compileall -q asm lang tests demo.py
python3 -m unittest discover -s tests -v
python3 demo.py
```

测试覆盖正确结果和负例，包括参考机器码、完整《草稿》、重复定义、合法类型引用、未知语句、缺失引号、内存寻址和标签拒绝。

## 依赖与集成状态

- Python >= 3.10；
- 当前代码和测试只使用 Python 标准库；
- 与 FSG-language 的自动集成、定理证明和模型语义验证仍未实现。

## 作者

蜉蝣子 ♡

## 许可证

MIT License，详见[《LICENSE》](LICENSE)。

---

*蜉熵阁 · MathFSG 项目*
