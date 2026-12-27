"""Сверка docs/grammar_reference.md с ключами frontend и кодами диагностик.

Новое поле в PATTERN/COMPONENT/POLICY/ROOT_KEYS или новый код в CODES
без упоминания в справочнике (в обратных кавычках) ломает этот тест.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

from tests_bootstrapper import init_testing_environment

init_testing_environment()

from vstuxls.grammar2d.compiler.diagnostics import CODES
from vstuxls.grammar2d.compiler.frontend import (
    COMPONENT_KEYS,
    PATTERN_KEYS,
    POLICY_KEYS,
    ROOT_KEYS,
)

DOC = Path(__file__).resolve().parent.parent / 'docs' / 'grammar_reference.md'
BACKTICK = re.compile(r'`([^`]+)`')


class GrammarReferenceDocTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = DOC.read_text(encoding='utf-8')
        cls.mentioned = set()
        for chunk in BACKTICK.findall(cls.text):
            # `overlap.mode` → also count as mentioning `overlap` and `mode` pieces;
            # for keys we require the exact key string somewhere in backticks.
            cls.mentioned.add(chunk)
            for part in chunk.replace(',', ' ').split():
                cls.mentioned.add(part.strip('[]{}():'))

    def test_doc_exists(self):
        self.assertTrue(DOC.is_file(), f'нет файла {DOC}')

    def _assert_keys_documented(self, keys: set[str], label: str) -> None:
        missing = sorted(k for k in keys if f'`{k}`' not in self.text)
        self.assertEqual(
            missing, [],
            f'{label}: ключи не упомянуты в {DOC.name} в обратных кавычках: {missing}',
        )

    def test_root_keys(self):
        self._assert_keys_documented(ROOT_KEYS, 'ROOT_KEYS')

    def test_pattern_keys(self):
        self._assert_keys_documented(PATTERN_KEYS, 'PATTERN_KEYS')

    def test_component_keys(self):
        self._assert_keys_documented(COMPONENT_KEYS, 'COMPONENT_KEYS')

    def test_policy_keys(self):
        self._assert_keys_documented(POLICY_KEYS, 'POLICY_KEYS')

    def test_cell_type_canonical_aliases_documented(self):
        for key in ('evicted_by', 'except', 'prefer_over', 'prefer'):
            self.assertIn(f'`{key}`', self.text, f'в справочнике нет `{key}`')

    def test_diagnostic_codes(self):
        missing = sorted(code for code in CODES if f'`{code}`' not in self.text)
        self.assertEqual(
            missing, [],
            f'CODES: коды не упомянуты в {DOC.name}: {missing}',
        )


if __name__ == '__main__':
    unittest.main()
