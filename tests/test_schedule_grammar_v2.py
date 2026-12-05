"""Тесты копии корпуса расписания в диалекте v2 (`tests/test_data/cnf_v2`)."""

import random
import unittest

from tests_bootstrapper import init_testing_environment

init_testing_environment()

from pathlib import Path

from vstuxls.converters.xlsx import ExcelGrid
from vstuxls.grammar2d.compiler import compile_grammar
from vstuxls.grammar2d.compiler.engine import Engine
from vstuxls.grammar2d.compiler.ir import Role
from vstuxls.grammar2d.compiler.fuzz import Fuzzer, check_case, generate_case

DATA = Path(__file__).parent / 'test_data'
CNF_V1 = DATA / 'cnf' / 'grammar_root.yml'
CNF_V2 = DATA / 'cnf_v2' / 'grammar_root.yml'
CNF_V2_DIR = DATA / 'cnf_v2'
MINI = DATA / 'ФЭВТ 3 курс 2026 mini.xlsx'

SIZE_MOVED = {
    'lesson_frame_1_group_2h__hor_layout': '1 x 3',
    'lesson_frame_1_group_2h_explicitly': '2+ x 3',
    'lesson_frame_1_group_2h_assumed': '2+ x 3',
    'lesson_frame_1_group_4h_explicitly': '2+ x 6',
    'lesson_frame_1_group_4h_assumed': '2+ x 6',
    'lesson_frame_1_group_6h_explicitly': '2+ x 9',
}

FORBID_PATTERNS = {
    'lesson_frame_1_group_4h_assumed': '_other_discipline',
    'frame_based_lesson_without_teacher': '_absent_teacher',
}

# Подстроки, которые должны встречаться в строках с префиксом `# v2:`.
V2_COMMENT_MARKERS = {
    'grammar_root.yml': [
        'типы ячеек общие',
        'kind: alt',
        'policies.discipline_with_single_group',
        'policies.discipline_with_groups_horizontal_layout',
        'frame_based_lesson',
    ],
    'lesson_frames.yml': [
        'kind: alt',
        'templates',
        'relations',
        'confidence',
        'exclusive',
    ],
    'specific_patterns.yml': [
        'room',
        'teacher',
        'policies.teacher_stack_3_unaligned',
        'policies.discipline_stack_2_unaligned',
    ],
}


def _size_str(size) -> str | None:
    if size is None:
        return None
    return f'{size[0]} x {size[1]}'


class ScheduleGrammarV2StructureTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = compile_grammar(CNF_V2)
        cls.ir = cls.result.ir

    def test_dialect_is_v2(self):
        self.assertEqual(2, self.ir.dialect)

    def test_no_v1_compat_diagnostics(self):
        codes = self.result.report.codes()
        self.assertNotIn('G020', codes)
        self.assertNotIn('POL004', codes)

    def test_only_known_geometry_error(self):
        errors = [d for d in self.result.report if d.severity.name == 'ERROR']
        geo = [d for d in errors if d.code.startswith('GEO')]
        other = [d for d in errors if not d.code.startswith('GEO') and d.code != 'LEX005']
        # известный GEO001 у lesson_frame_1_group_2h__hor_layout (есть и на v1)
        self.assertTrue(all(d.pattern == 'lesson_frame_1_group_2h__hor_layout' for d in geo), geo)
        self.assertEqual([], other, [d.format() for d in other])

    def test_component_sizes_moved_to_patterns(self):
        for name in SIZE_MOVED:
            p = self.ir[name]
            self.assertIsNotNone(p.size, name)
            disc = next(c for c in p.components if c.name == 'discipline')
            self.assertIsNone(disc.size, f'{name}.discipline still has size')

    def test_forbid_components(self):
        for pname, cname in FORBID_PATTERNS.items():
            c = self.ir[pname].component(cname)
            self.assertIsNotNone(c, f'{pname}.{cname}')
            self.assertEqual(Role.FORBID, c.role)
            self.assertFalse(c.optional)

    def test_v2_comments_present(self):
        for fname, needles in V2_COMMENT_MARKERS.items():
            text = (CNF_V2_DIR / fname).read_text(encoding='utf-8')
            self.assertIn('# v2:', text, fname)
            v2_lines = [line for line in text.splitlines() if line.lstrip().startswith('# v2:')]
            for n in needles:
                self.assertTrue(any(n in line for line in v2_lines),
                                f'{fname}: expected `# v2:` containing `{n}`')


class ScheduleGrammarV2RootTestCase(unittest.TestCase):
    def test_root_box_matches_v1_engine(self):
        grid = ExcelGrid.read_xlsx(MINI)
        v1 = compile_grammar(CNF_V1, lexical=False, ambiguity=False, geometry=False).ir
        v2 = compile_grammar(CNF_V2, lexical=False, ambiguity=False, geometry=False).ir
        r1 = Engine(v1).run(grid)
        r2 = Engine(v2).run(grid)
        self.assertEqual(1, len(r1.roots), r1.roots)
        self.assertEqual(1, len(r2.roots), r2.roots)
        self.assertEqual(r1.roots[0].box, r2.roots[0].box)
        self.assertEqual('schedule', r2.roots[0].pattern)


class ScheduleGrammarV2FuzzTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ir = compile_grammar(CNF_V2, lexical=False, ambiguity=False, geometry=False).ir

    def _fuzz_pattern(self, name: str, count: int = 3):
        fz = Fuzzer(self.ir, random.Random(0))
        generated = 0
        for seed in range(count):
            case = generate_case(self.ir, name, seed, fuzzer=fz)
            if case is None:
                continue
            generated += 1
            self.assertEqual([], check_case(self.ir, case), case.render())
        self.assertGreaterEqual(generated, 1, f'не удалось породить ни одной таблицы для `{name}`')

    def test_fuzz_groups_header(self):
        self._fuzz_pattern('groups_header')

    def test_fuzz_day_datetime(self):
        self._fuzz_pattern('day_datetime')


if __name__ == '__main__':
    unittest.main()
