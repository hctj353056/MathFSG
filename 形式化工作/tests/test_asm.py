import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from asm import assemble
from asm.encoder import EncodeError


class AssemblerReferenceTests(unittest.TestCase):
    def test_gnu_reference_cases(self):
        cases = {
            'push r8': '4150',
            'pop r8': '4158',
            'mov rax, rbx': '4889d8',
            'add rax, rbx': '4801d8',
            'neg rax': '48f7d8',
            'inc rax': '48ffc0',
            'sub rax, rbx': '4829d8',
            'cmp rax, rbx': '4839d8',
        }
        for source, expected in cases.items():
            with self.subTest(source=source):
                self.assertEqual(assemble(source).hex(), expected)

    def test_width_and_extended_register_cases(self):
        cases = {
            'mov eax, ebx': '89d8',
            'mov ax, bx': '6689d8',
            'mov al, bl': '88d8',
            'mov r8, r9': '4d89c8',
            'dec r8': '49ffc8',
            'not rax': '48f7d0',
            'xor rax, rbx': '4831d8',
            'test rax, rbx': '4885d8',
            'add rax, -1': '4883c0ff',
        }
        for source, expected in cases.items():
            with self.subTest(source=source):
                self.assertEqual(assemble(source).hex(), expected)

    def test_existing_assembly_example(self):
        source = 'mov rax, 1\nadd rax, rbx\nnop'
        self.assertEqual(assemble(source).hex(), '48c7c0010000004801d890')

    def test_immediate_mov(self):
        self.assertEqual(assemble('mov rax, 1').hex(), '48c7c001000000')

    def test_memory_is_rejected_instead_of_misencoded(self):
        with self.assertRaises(EncodeError):
            assemble('mov rax, [rbx]')

    def test_labels_are_rejected_until_relocation_exists(self):
        with self.assertRaises(SyntaxError):
            assemble('start:\njmp start')

    def test_missing_operands_are_rejected(self):
        for source in ['push', 'call', 'mov rax,']:
            with self.subTest(source=source), self.assertRaises(EncodeError):
                assemble(source)

    def test_high_8_registers_cannot_use_rex(self):
        with self.assertRaises(EncodeError):
            assemble('mov ah, r8b')


if __name__ == '__main__':
    unittest.main()
