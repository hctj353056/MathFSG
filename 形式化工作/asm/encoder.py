"""
x86-64 汇编器 - 指令编码器

当前实现只接受经过回归验证的寄存器与立即数指令子集。
内存寻址和标签重定位尚未实现，必须显式拒绝，不能输出猜测编码。
"""

from .parser import Instruction, Operand


REG_ENCODING = {
    'rax': 0, 'rcx': 1, 'rdx': 2, 'rbx': 3,
    'rsp': 4, 'rbp': 5, 'rsi': 6, 'rdi': 7,
    'r8': 8, 'r9': 9, 'r10': 10, 'r11': 11,
    'r12': 12, 'r13': 13, 'r14': 14, 'r15': 15,
    'eax': 0, 'ecx': 1, 'edx': 2, 'ebx': 3,
    'esp': 4, 'ebp': 5, 'esi': 6, 'edi': 7,
    'r8d': 8, 'r9d': 9, 'r10d': 10, 'r11d': 11,
    'r12d': 12, 'r13d': 13, 'r14d': 14, 'r15d': 15,
    'ax': 0, 'cx': 1, 'dx': 2, 'bx': 3,
    'sp': 4, 'bp': 5, 'si': 6, 'di': 7,
    'r8w': 8, 'r9w': 9, 'r10w': 10, 'r11w': 11,
    'r12w': 12, 'r13w': 13, 'r14w': 14, 'r15w': 15,
    'al': 0, 'cl': 1, 'dl': 2, 'bl': 3,
    'spl': 4, 'bpl': 5, 'sil': 6, 'dil': 7,
    'r8b': 8, 'r9b': 9, 'r10b': 10, 'r11b': 11,
    'r12b': 12, 'r13b': 13, 'r14b': 14, 'r15b': 15,
    'ah': 4, 'ch': 5, 'dh': 6, 'bh': 7,
}

REG_SIZES = {}
for _name in (
    'rax rcx rdx rbx rsp rbp rsi rdi r8 r9 r10 r11 r12 r13 r14 r15'
).split():
    REG_SIZES[_name] = 8
for _name in (
    'eax ecx edx ebx esp ebp esi edi r8d r9d r10d r11d r12d r13d r14d r15d'
).split():
    REG_SIZES[_name] = 4
for _name in (
    'ax cx dx bx sp bp si di r8w r9w r10w r11w r12w r13w r14w r15w'
).split():
    REG_SIZES[_name] = 2
for _name in (
    'al cl dl bl spl bpl sil dil r8b r9b r10b r11b r12b r13b r14b r15b '
    'ah ch dh bh'
).split():
    REG_SIZES[_name] = 1

HIGH_8_REGS = {'ah', 'ch', 'dh', 'bh'}
REX_REQUIRED_8_REGS = {'spl', 'bpl', 'sil', 'dil'}


class Encoder:
    """对已验证的 x86-64 指令子集进行编码。"""

    @classmethod
    def encode(cls, instructions: list[Instruction]) -> bytes:
        code = bytearray()
        for instr in instructions:
            try:
                code.extend(cls._encode_instruction(instr))
            except EncodeError as exc:
                raise EncodeError(f"编码失败 at line {instr.line}: {exc}") from exc
            except Exception as exc:
                raise EncodeError(f"编码失败 at line {instr.line}: {exc}") from exc
        return bytes(code)

    @classmethod
    def _encode_instruction(cls, instr: Instruction) -> bytes:
        mnemonic = instr.mnemonic
        ops = instr.operands

        if mnemonic in {'NOP', 'HLT', 'RET'}:
            cls._require_operands(ops, 0, mnemonic)
            return {'NOP': b'\x90', 'HLT': b'\xf4', 'RET': b'\xc3'}[mnemonic]
        if mnemonic in {'PUSH', 'POP'}:
            return cls._encode_push_pop(mnemonic, ops)
        if mnemonic in {'NOT', 'NEG', 'INC', 'DEC'}:
            return cls._encode_unary(mnemonic, ops)
        if mnemonic == 'CALL':
            return cls._encode_call(ops)
        if mnemonic == 'JMP':
            return cls._encode_jmp(ops)

        jcc = {
            'JE': 0x74, 'JZ': 0x74, 'JNE': 0x75, 'JNZ': 0x75,
            'JL': 0x7c, 'JLE': 0x7e, 'JG': 0x7f, 'JGE': 0x7d,
        }
        if mnemonic in jcc:
            return cls._encode_jcc(ops, jcc[mnemonic])
        if mnemonic in {'MOV', 'MOVQ'}:
            return cls._encode_mov(ops)
        if mnemonic in {'ADD', 'ADDQ', 'SUB', 'SUBQ', 'CMP'}:
            normalized = mnemonic.removesuffix('Q')
            return cls._encode_arith(normalized, ops)
        if mnemonic in {'AND', 'OR', 'XOR'}:
            return cls._encode_logic(mnemonic, ops)
        if mnemonic == 'TEST':
            return cls._encode_test(ops)
        raise EncodeError(f"不支持的指令: {mnemonic}")

    @classmethod
    def _encode_mov(cls, ops: list[Operand]) -> bytes:
        cls._require_operands(ops, 2, 'MOV')
        dst, src = ops
        cls._reject_memory(dst, src)
        if dst.type == 'reg' and src.type == 'imm':
            size = cls._reg_size(dst)
            cls._check_immediate(src.value, size)
            prefix = cls._prefix(dst, w=(size == 8), size=size)
            opcode = b'\xc6' if size == 1 else b'\xc7'
            imm_size = 1 if size == 1 else (2 if size == 2 else 4)
            return prefix + opcode + cls._modrm(3, 0, dst.value) + cls._imm(src.value, imm_size)
        if dst.type == 'reg' and src.type == 'reg':
            return cls._encode_rm_reg(dst, src, 0x88, 0x89)
        raise EncodeError("MOV 目前只支持寄存器与立即数操作数")

    @classmethod
    def _encode_push_pop(cls, mnemonic: str, ops: list[Operand]) -> bytes:
        cls._require_operands(ops, 1, mnemonic)
        op = ops[0]
        cls._reject_memory(op)
        if op.type == 'imm' and mnemonic == 'PUSH':
            if -128 <= op.value <= 127:
                return b'\x6a' + cls._imm(op.value, 1)
            cls._check_immediate(op.value, 4)
            return b'\x68' + cls._imm(op.value, 4)
        if op.type != 'reg' or cls._reg_size(op) != 8:
            raise EncodeError(f"{mnemonic} 目前只支持 64 位寄存器" + ("或立即数" if mnemonic == 'PUSH' else ""))
        code = cls._reg_code(op.value)
        rex = bytes([0x41]) if code >= 8 else b''
        base = 0x50 if mnemonic == 'PUSH' else 0x58
        return rex + bytes([base | (code & 7)])

    @classmethod
    def _encode_arith(cls, mnemonic: str, ops: list[Operand]) -> bytes:
        cls._require_operands(ops, 2, mnemonic)
        dst, src = ops
        cls._reject_memory(dst, src)
        digits = {'ADD': 0, 'SUB': 5, 'CMP': 7}
        opcodes = {
            'ADD': (0x00, 0x01),
            'SUB': (0x28, 0x29),
            'CMP': (0x38, 0x39),
        }
        if dst.type == 'reg' and src.type == 'imm':
            return cls._encode_imm_group(dst, src, digits[mnemonic])
        if dst.type == 'reg' and src.type == 'reg':
            opcode8, opcode = opcodes[mnemonic]
            return cls._encode_rm_reg(dst, src, opcode8, opcode)
        raise EncodeError(f"{mnemonic} 目前只支持寄存器与立即数操作数")

    @classmethod
    def _encode_logic(cls, mnemonic: str, ops: list[Operand]) -> bytes:
        cls._require_operands(ops, 2, mnemonic)
        dst, src = ops
        cls._reject_memory(dst, src)
        if dst.type != 'reg' or src.type != 'reg':
            raise EncodeError(f"{mnemonic} 目前只支持寄存器之间的运算")
        opcode8, opcode = {
            'AND': (0x20, 0x21),
            'OR': (0x08, 0x09),
            'XOR': (0x30, 0x31),
        }[mnemonic]
        return cls._encode_rm_reg(dst, src, opcode8, opcode)

    @classmethod
    def _encode_test(cls, ops: list[Operand]) -> bytes:
        cls._require_operands(ops, 2, 'TEST')
        dst, src = ops
        cls._reject_memory(dst, src)
        if dst.type != 'reg' or src.type != 'reg':
            raise EncodeError("TEST 目前只支持寄存器之间的运算")
        return cls._encode_rm_reg(dst, src, 0x84, 0x85)

    @classmethod
    def _encode_unary(cls, mnemonic: str, ops: list[Operand]) -> bytes:
        cls._require_operands(ops, 1, mnemonic)
        op = ops[0]
        cls._reject_memory(op)
        if op.type != 'reg':
            raise EncodeError(f"{mnemonic} 目前只支持寄存器操作数")
        size = cls._reg_size(op)
        digit = {'NOT': 2, 'NEG': 3, 'INC': 0, 'DEC': 1}[mnemonic]
        if mnemonic in {'NOT', 'NEG'}:
            opcode8, opcode = 0xf6, 0xf7
        else:
            opcode8, opcode = 0xfe, 0xff
        prefix = cls._prefix(op, w=(size == 8), size=size)
        return prefix + bytes([opcode8 if size == 1 else opcode]) + cls._modrm(3, digit, op.value)

    @classmethod
    def _encode_imm_group(cls, dst: Operand, src: Operand, digit: int) -> bytes:
        size = cls._reg_size(dst)
        value = src.value
        prefix = cls._prefix(dst, w=(size == 8), size=size)
        if size == 1:
            cls._check_immediate(value, 1)
            return prefix + b'\x80' + cls._modrm(3, digit, dst.value) + cls._imm(value, 1)
        cls._check_immediate(value, size)
        if -128 <= value <= 127:
            return prefix + b'\x83' + cls._modrm(3, digit, dst.value) + cls._imm(value, 1)
        imm_size = 2 if size == 2 else 4
        return prefix + b'\x81' + cls._modrm(3, digit, dst.value) + cls._imm(value, imm_size)

    @classmethod
    def _encode_rm_reg(cls, dst: Operand, src: Operand, opcode8: int, opcode: int) -> bytes:
        dst_size = cls._reg_size(dst)
        src_size = cls._reg_size(src)
        if dst_size != src_size:
            raise EncodeError("两个寄存器的位宽必须相同")
        prefix = cls._binary_prefix(dst, src, dst_size)
        return prefix + bytes([opcode8 if dst_size == 1 else opcode]) + cls._modrm(3, src.value, dst.value)

    @classmethod
    def _encode_jcc(cls, ops: list[Operand], opcode: int) -> bytes:
        cls._require_operands(ops, 1, '条件跳转')
        op = ops[0]
        if op.type != 'imm' or not -128 <= op.value <= 127:
            raise EncodeError("条件跳转目前只接受 8 位有符号相对偏移")
        return bytes([opcode]) + cls._imm(op.value, 1)

    @classmethod
    def _encode_jmp(cls, ops: list[Operand]) -> bytes:
        cls._require_operands(ops, 1, 'JMP')
        op = ops[0]
        cls._reject_memory(op)
        if op.type == 'imm':
            if -128 <= op.value <= 127:
                return b'\xeb' + cls._imm(op.value, 1)
            cls._check_immediate(op.value, 4)
            return b'\xe9' + cls._imm(op.value, 4)
        if op.type == 'reg' and cls._reg_size(op) == 8:
            prefix = cls._prefix(op, w=False, size=8)
            return prefix + b'\xff' + cls._modrm(3, 4, op.value)
        raise EncodeError("JMP 需要 64 位寄存器或相对偏移")

    @classmethod
    def _encode_call(cls, ops: list[Operand]) -> bytes:
        cls._require_operands(ops, 1, 'CALL')
        op = ops[0]
        cls._reject_memory(op)
        if op.type == 'imm':
            cls._check_immediate(op.value, 4)
            return b'\xe8' + cls._imm(op.value, 4)
        if op.type == 'reg' and cls._reg_size(op) == 8:
            prefix = cls._prefix(op, w=False, size=8)
            return prefix + b'\xff' + cls._modrm(3, 2, op.value)
        raise EncodeError("CALL 需要 64 位寄存器或相对偏移")

    @classmethod
    def _prefix(cls, reg: Operand, w: bool, size: int) -> bytes:
        name = reg.value
        code = cls._reg_code(name)
        prefix = b'\x66' if size == 2 else b''
        rex_value = 0x40 | (0x08 if w else 0) | (0x01 if code >= 8 else 0)
        if size == 1 and name in REX_REQUIRED_8_REGS:
            rex_value = 0x40 | (0x01 if code >= 8 else 0)
        rex = bytes([rex_value]) if rex_value != 0x40 or name in REX_REQUIRED_8_REGS else b''
        cls._validate_high_8([name], rex)
        return prefix + rex

    @classmethod
    def _binary_prefix(cls, dst: Operand, src: Operand, size: int) -> bytes:
        dst_name, src_name = dst.value, src.value
        dst_code, src_code = cls._reg_code(dst_name), cls._reg_code(src_name)
        prefix = b'\x66' if size == 2 else b''
        rex_value = 0x40
        if size == 8:
            rex_value |= 0x08
        if src_code >= 8:
            rex_value |= 0x04
        if dst_code >= 8:
            rex_value |= 0x01
        needs_plain_rex = size == 1 and (
            dst_name in REX_REQUIRED_8_REGS or src_name in REX_REQUIRED_8_REGS
        )
        rex = bytes([rex_value]) if rex_value != 0x40 or needs_plain_rex else b''
        cls._validate_high_8([dst_name, src_name], rex)
        return prefix + rex

    @staticmethod
    def _validate_high_8(names: list[str], rex: bytes) -> None:
        if rex and any(name in HIGH_8_REGS for name in names):
            raise EncodeError("AH/CH/DH/BH 不能与 REX 前缀共同使用")

    @staticmethod
    def _modrm(mod: int, reg: int | str, rm: str) -> bytes:
        if mod not in {0, 1, 2, 3}:
            raise EncodeError("非法 ModR/M mod 值")
        reg_code = reg if isinstance(reg, int) else REG_ENCODING[reg]
        rm_code = REG_ENCODING[rm]
        return bytes([(mod << 6) | ((reg_code & 7) << 3) | (rm_code & 7)])

    @classmethod
    def _reg_code(cls, name: str) -> int:
        if name not in REG_ENCODING:
            raise EncodeError(f"未知寄存器: {name}")
        return REG_ENCODING[name]

    @classmethod
    def _reg_size(cls, operand: Operand) -> int:
        cls._reg_code(operand.value)
        return REG_SIZES[operand.value]

    @staticmethod
    def _require_operands(ops: list[Operand], count: int, mnemonic: str) -> None:
        if len(ops) != count:
            raise EncodeError(f"{mnemonic} 需要 {count} 个操作数，实际得到 {len(ops)} 个")

    @staticmethod
    def _reject_memory(*ops: Operand) -> None:
        if any(op.type == 'mem' for op in ops):
            raise EncodeError("内存寻址尚未实现，已拒绝生成未经验证的机器码")

    @staticmethod
    def _check_immediate(value: int, size: int) -> None:
        bits = size * 8
        signed_min = -(1 << (bits - 1))
        unsigned_max = (1 << bits) - 1
        if not signed_min <= value <= unsigned_max:
            raise EncodeError(f"立即数 {value} 超出 {bits} 位可编码范围")

    @staticmethod
    def _imm(value: int, size: int) -> bytes:
        mask = (1 << (size * 8)) - 1
        return (value & mask).to_bytes(size, 'little', signed=False)


class EncodeError(Exception):
    """编码错误。"""
