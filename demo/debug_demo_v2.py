import argparse
import sys
from pathlib import Path

from loguru import logger

from vstuxls.converters.xlsx import ExcelGrid
from vstuxls.grammar2d.compiler import compile_grammar
from vstuxls.grammar2d.compiler.diagnostics import Severity
from vstuxls.grammar2d.compiler.engine import Engine
from vstuxls.services import EngineDebugExporter

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / 'tests' / 'test_data'


def parse_args() -> argparse.Namespace:
    default_grammar = DATA / 'cnf_v2' / 'grammar_root.yml'
    default_input = DATA / 'ОН_ФЭУ_3 курс.xlsx'
    default_output = ROOT / 'data' / 'debug_engine_v2'

    parser = argparse.ArgumentParser(
        description='Run v2 engine with lexer and pattern debug exports (JSON/Excel).',
    )
    parser.add_argument('--grammar', type=Path, default=default_grammar)
    parser.add_argument('--input', type=Path, default=default_input)
    parser.add_argument('--output', type=Path, default=default_output)
    parser.add_argument(
        '--json',
        action='store_true',
        help='Export JSON (enabled by default).',
    )
    parser.add_argument('--no-json', dest='enable_json', action='store_false', help=argparse.SUPPRESS)
    parser.add_argument(
        '--excel',
        action='store_true',
        help='Export Excel copies (enabled by default).',
    )
    parser.add_argument('--no-excel', dest='enable_excel', action='store_false', help=argparse.SUPPRESS)
    parser.set_defaults(enable_json=True, enable_excel=True)
    parser.add_argument(
        '--print-compile-report',
        action='store_true',
        help='Вывести полный отчёт компилятора (по умолчанию только ошибки).',
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    logger.info('Compiling grammar {}', args.grammar)
    compile_result = compile_grammar(args.grammar)
    report = compile_result.report
    if report.has_errors:
        print(report.format())
        return 1
    if args.print_compile_report:
        print(report.format())
    else:
        n_warn = len(list(report.at_least(Severity.WARNING)))
        if n_warn:
            logger.info('Compiler warnings: {} (use --print-compile-report for details)', n_warn)

    logger.info('Loading {}', args.input)
    grid = ExcelGrid.read_xlsx(args.input)

    logger.info('Running v2 engine…')
    engine_result = Engine(compile_result.ir).run(grid)

    logger.info('Roots: {}', len(engine_result.roots))
    for w in engine_result.warnings:
        logger.warning('engine: {}', w)
    if engine_result.roots:
        print(engine_result.roots[0].tree())

    exporter = EngineDebugExporter(
        output_dir=args.output,
        enable_json=args.enable_json,
        enable_excel=args.enable_excel,
    )
    exporter.export_all(grid, engine_result)
    logger.info('Debug artifacts saved under {}', args.output.resolve())

    return 0 if engine_result.roots else 1


if __name__ == '__main__':
    sys.exit(main())