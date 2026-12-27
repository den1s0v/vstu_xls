import argparse
import json
from importlib.resources import files
from pathlib import Path

from loguru import logger

from vstuxls.converters.xlsx import ExcelGrid
from vstuxls.export.vstu import export_schedule_document_as_json
from vstuxls.grammar2d import read_grammar
from vstuxls.grammar2d.Match2d import Match2d
from vstuxls.services import DocumentParsingService, WaveDebugExporter

DEFAULT_XLSX_NAME = 'ФЭВТ 3 курс 2026.xlsx'
# DEFAULT_XLSX_NAME = 'ОН_ФЭУ_3 курс_v2.xlsx'
# DEFAULT_XLSX_NAME = 'Сборник_расписаний_1.xlsx'
# DEFAULT_XLSX_NAME = 'Сборник_расписаний_2.xlsx'

def parse_args() -> argparse.Namespace:
    root_dir = Path(__file__).parent.parent
    data_dir = root_dir / 'tests' / 'test_data'
    default_grammar = Path(str(data_dir / "cnf" / "grammar_root.yml"))
    default_input = data_dir / DEFAULT_XLSX_NAME
    default_output = root_dir / "data" / "debug_waves"

    parser = argparse.ArgumentParser(
        description="Run grammar matching with wave-level debug exports.",
    )
    parser.add_argument(
        "--grammar",
        type=Path,
        default=default_grammar,
        help=f"Path to grammar YAML (default: {default_grammar})",
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=default_input,
        help=f"Path to XLSX document (default: {default_input})",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=default_output,
        help=f"Directory to store debug exports (default: {default_output})",
    )
    parser.add_argument(
        "--waves-json",
        action="store_true",
        help="Export wave snapshots as JSON (enabled by default).",
    )
    parser.add_argument(
        "--no-json",
        dest="waves_json",
        action="store_false",
        help=argparse.SUPPRESS,
    )
    parser.add_argument(
        "--waves-excel",
        action="store_true",
        help="Export wave snapshots as Excel copies (enabled by default).",
    )
    parser.add_argument(
        "--no-excel",
        dest="waves_excel",
        action="store_false",
        help=argparse.SUPPRESS,
    )
    parser.set_defaults(
        waves_json=True,
        waves_excel=True,
    )
    parser.add_argument(
        "--no-diagnostics",
        action="store_true",
        help="Не сохранять parsing_diagnostics.json в каталог --output.",
    )
    parser.add_argument(
        "--trace-pattern",
        action="append",
        default=[],
        help="Паттерн(ы), для которых писать matcher_trace.json. Можно указывать несколько раз.",
    )
    parser.add_argument(
        "--trace-max-events",
        type=int,
        default=5000,
        help="Ограничение на общее число событий в matcher_trace.json (default: 50000).",
    )
    parser.add_argument(
        "--trace-max-events-per-pattern",
        type=int,
        default=100,
        help="Ограничение на число событий на один pattern (default: 10000).",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    logger.info("Reading grammar from {}", args.grammar)
    grammar = read_grammar(args.grammar)

    logger.info("Loading document {}", args.input)
    grid = ExcelGrid.read_xlsx(args.input)

    exporter = WaveDebugExporter(
        output_dir=args.output,
        enable_json=args.waves_json,
        enable_excel=args.waves_excel,
        only_wave_indices=(0, 1, 4,5,6,7,8, 9)  # for all: omit / pass empty
    )

    service = DocumentParsingService(
        grammar=grammar,
        wave_exporter=exporter,
        diagnostics_output_dir=None if args.no_diagnostics else args.output,
        document_source_path=args.input,
        grammar_source_path=args.grammar,
    )
    service.set_trace_output_dir(
        args.output,
        patterns=args.trace_pattern or None,
        max_events=args.trace_max_events,
        max_events_per_pattern=args.trace_max_events_per_pattern,
    )

    logger.info("Running grammar matcher…")
    matches = service.parse_document(grid)

    logger.info("Done. Found {} root matches.", len(matches))
    if matches:
        logger.info("First match: {}", matches[0])

        logger.info("Analyzing unused patterns…")
        service.export_final_report(document_match=matches[0])

    logger.info("Wave artifacts are saved under {}", args.output.resolve())
    if not args.no_diagnostics:
        logger.info("Parsing diagnostics: {}", (args.output / "parsing_diagnostics.json").resolve())

    if 1 and matches:
        json_path = args.output.resolve() / f"document_match.json"
        document_match: Match2d = matches[0]
        # convert to json
        json_data = document_match.get_content()
        json_as_string = json.dumps(json_data, indent=2, ensure_ascii=False)
        json_path.open("w", encoding="utf-8").write(json_as_string)


        # Экспортируем JSON-расписание в общую папку импорта
        json_path = args.output.resolve() / f"schedule-exported.json"

        export_schedule_document_as_json(
            matches[0],
            dst_path=str(json_path),
            source_path=args.input,
        )
        logger.info("  Exported JSON schedule to {}", json_path.resolve())


if __name__ == "__main__":
    main()

