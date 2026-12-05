# MathFSG Formalization Work

> Language tooling, static checks, an x86-64 instruction subset, and regression tests for MathFSG.

## Current Capabilities

- Parse and register definitions, notation templates, types, assertions, assertion references, formats, logics, symbolic signatures, and theorem text;
- Report undefined references, duplicate definitions, unknown result types, invalid assertion references, ordinary definition cycles, and selected closure issues;
- Reject unknown characters, unknown statements, unclosed strings, and missing content with source locations;
- Encode a regression-tested x86-64 subset of register and immediate instructions.

**Boundaries:** registering theorem text is not theorem proving. `ModelChecker` retains its legacy name but performs heuristic static checks; it does not build models or verify semantic satisfaction. Memory addressing and label relocation are not implemented and are rejected explicitly instead of being encoded speculatively.

## Quick Start

Python 3.10 or newer is required. The current code and tests use only the standard library. Run these commands from `形式化工作/`.

### Run the language demo

```bash
python3 demo.py
```

### Use the actual Python API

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

`run()` returns a `MathFSG` state object. Its `defines`, `types`, `asserts`, `formats`, `logics`, `symbols`, and `theorems` attributes are available for inspection. `check_all()` returns a list of static issues.

### Use the assembler subset

```python
from asm import assemble

code = assemble("mov rax, rbx\nadd rax, rbx")
print(code.hex())  # 4889d84801d8
```

## Project Structure

The tree below is rooted at `形式化工作/`:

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

## Modules

### Language layer `lang/`

| Module | Responsibility |
|--------|----------------|
| `parser.py` | Lexing, parsing, complete statement registration, and duplicate-definition records |
| `interpreter.py` | State loading, inspection, limited evaluation, and static-check entry points |
| `model_checker.py` | Static checks for references, duplicates, result types, cycles, and closure |

Definitions using `定义 name 写作 '...'` are notation templates, not ordinary value definitions in cycle analysis. `定理 ...` statements are registered as text only; no proof is implied.

### Assembly layer `asm/`

| Module | Responsibility |
|--------|----------------|
| `config.json` | Instruction and register configuration |
| `tokenizer.py` | Lexical analysis |
| `parser.py` | Operand parsing and explicit rejection of unresolved labels |
| `encoder.py` | Encoding for the verified subset and explicit rejection of unsupported forms |

Tests cover supported forms of `MOV`, `ADD`, `SUB`, `CMP`, `AND`, `OR`, `XOR`, `TEST`, `PUSH`, `POP`, `NOT`, `NEG`, `INC`, `DEC`, and related instructions. Unsupported instructions and addressing forms must fail explicitly.

## Verification

```bash
python3 -m compileall -q asm lang tests demo.py
python3 -m unittest discover -s tests -v
python3 demo.py
```

The suite includes positive and negative cases: reference machine code, the full draft, duplicate definitions, valid type references, unknown statements, unclosed strings, memory operands, and unresolved labels.

## Dependencies and Integration Status

- Python >= 3.10;
- Only the Python standard library is used by current code and tests;
- Automatic FSG-language integration, theorem proving, and model-semantic verification remain unimplemented.

## Author

FuYou ♡

## License

MIT License. See [LICENSE](LICENSE).

---

*FuShangGe · MathFSG Project*
