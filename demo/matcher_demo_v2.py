import sys
from pathlib import Path

from loguru import logger

from vstuxls.converters.xlsx import ExcelGrid
from vstuxls.grammar2d.compiler import compile_grammar
from vstuxls.grammar2d.compiler.diagnostics import Severity
from vstuxls.grammar2d.compiler.engine import Engine

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / 'tests' / 'test_data'
DEFAULT_GRAMMAR = DATA / 'cnf_v2' / 'grammar_root.yml'
DEFAULT_INPUT = DATA / 'ОН_ФЭУ_3 курс.xlsx'


def main() -> int:
    logger.remove()
    logger.add(sys.stderr, level='INFO')

    grammar_path = DEFAULT_GRAMMAR
    input_path = DEFAULT_INPUT

    logger.info('Compiling grammar {}', grammar_path)
    compile_result = compile_grammar(grammar_path)
    report = compile_result.report
    if report.has_errors:
        print(report.format())
        return 1
    warnings = list(report.at_least(Severity.WARNING))
    if warnings:
        logger.info('Compiler warnings: {}', len(warnings))

    logger.info('Loading {}', input_path)
    grid = ExcelGrid.read_xlsx(input_path)

    engine_result = Engine(compile_result.ir).run(grid)

    print(f'Roots found: {len(engine_result.roots)}')
    for w in engine_result.warnings:
        print(f'warning: {w}')

    if not engine_result.roots:
        print('No root match — check engine warnings and compiler LEX diagnostics.', file=sys.stderr)
        return 1

    print(engine_result.roots[0].tree())
    return 0


if __name__ == '__main__':
    sys.exit(main())