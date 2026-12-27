"""Отладочный экспорт результатов нового движка (`Engine`): лексер и совпадения паттернов."""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from openpyxl.comments import Comment
from openpyxl.styles import PatternFill

from vstuxls.grammar2d.compiler.engine import EngineResult, NMatch
from vstuxls.grid import Grid
from vstuxls.services.debugging.wave_exporter import DEFAULT_COLOR_PALETTE, WaveDebugExporter

try:
    from vstuxls.converters.xlsx import ExcelGrid
except ModuleNotFoundError:  # pragma: no cover
    ExcelGrid = None  # type: ignore[assignment]

RectT = tuple[int, int, int, int]


@dataclass(slots=True)
class EngineDebugExporter:
    """Экспорт `cell_lex` и всех `EngineResult.matches` в JSON и аннотированный Excel."""

    output_dir: Path
    enable_json: bool = True
    enable_excel: bool = True
    palette: Sequence[str] = field(default_factory=lambda: tuple(DEFAULT_COLOR_PALETTE))

    def export_all(self, grid: Grid | None, result: EngineResult) -> None:
        if not (self.enable_json or self.enable_excel):
            return
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.export_lexer(grid, result)
        self.export_patterns(grid, result)

    def export_lexer(self, grid: Grid | None, result: EngineResult) -> None:
        if self.enable_json:
            self._export_lexer_json(result)
        if self.enable_excel and self._grid_supports_excel(grid):
            self._export_lexer_excel(grid, result)  # type: ignore[arg-type]

    def export_patterns(self, grid: Grid | None, result: EngineResult) -> None:
        flat = [m for ms in result.matches.values() for m in ms]
        if self.enable_json:
            self._export_patterns_json(flat)
        if self.enable_excel and self._grid_supports_excel(grid):
            self._export_patterns_excel(grid, flat)  # type: ignore[arg-type]

    def _export_lexer_json(self, result: EngineResult) -> None:
        texts = {box: text for box, text in result.cells}
        type_counts: dict[str, int] = {}
        cells = []
        for box, lex in result.cell_lex.items():
            if not lex:
                continue
            primary, _ = lex[0]
            type_counts[primary] = type_counts.get(primary, 0) + 1
            cells.append({
                'box': _box_dict(box),
                'text': texts.get(box, ''),
                'types': [{'name': n, 'confidence': c} for n, c in lex],
            })

        data = {
            'type_counts': dict(sorted(type_counts.items(), key=lambda kv: (-kv[1], kv[0]))),
            'cells': cells,
        }
        (self.output_dir / 'lexer.json').write_text(
            json.dumps(data, ensure_ascii=False, indent=2),
            encoding='utf-8',
        )

    def _export_patterns_json(self, matches: list[NMatch]) -> None:
        counts: dict[str, int] = {}
        for m in matches:
            counts[m.pattern] = counts.get(m.pattern, 0) + 1
        data = {
            'patterns': dict(sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))),
            'matches': [_serialize_nmatch(m) for m in matches],
        }
        (self.output_dir / 'patterns.json').write_text(
            json.dumps(data, ensure_ascii=False, indent=2),
            encoding='utf-8',
        )

    def _export_lexer_excel(self, grid: ExcelGrid, result: EngineResult) -> None:
        workbook = WaveDebugExporter._clone_workbook(grid)
        worksheet = workbook[grid._worksheet.title]
        WaveDebugExporter._clear_cell_fills(worksheet)
        border = WaveDebugExporter._make_border()
        texts = {box: text for box, text in result.cells}
        colors = self._resolve_colors_for_names(
            sorted({lex[0][0] for lex in result.cell_lex.values() if lex}),
        )
        for box, lex in result.cell_lex.items():
            if not lex:
                continue
            primary, _ = lex[0]
            fill = PatternFill(
                start_color=colors[primary],
                end_color=colors[primary],
                fill_type='solid',
            )
            left, top, right, bottom = box
            for row in range(top, bottom):
                for col in range(left, right):
                    cell = worksheet.cell(row=row + 1, column=col + 1)
                    cell.fill = fill
                    cell.border = border
            text = (texts.get(box) or '').strip()
            lines = [text] if text else []
            lines.extend(f'{n}: {c:.2f}' for n, c in lex)
            annotation = '\n'.join(lines)
            try:
                worksheet.cell(row=top + 1, column=left + 1).comment = Comment(
                    text=annotation,
                    author='Lexer',
                )
            except (AttributeError, OSError):
                pass
        workbook.save(self.output_dir / 'lexer.xlsx')

    def _export_patterns_excel(self, grid: ExcelGrid, matches: list[NMatch]) -> None:
        workbook = WaveDebugExporter._clone_workbook(grid)
        worksheet = workbook[grid._worksheet.title]
        WaveDebugExporter._clear_cell_fills(worksheet)
        border = WaveDebugExporter._make_border()
        colors = self._resolve_colors_for_names(sorted({m.pattern for m in matches}))
        cell_to_best: dict[tuple[int, int], tuple[NMatch, float]] = {}
        for m in matches:
            if not m.box:
                continue
            left, top, right, bottom = m.box
            for row in range(top, bottom):
                for col in range(left, right):
                    key = (row, col)
                    if key not in cell_to_best or m.precision > cell_to_best[key][1]:
                        cell_to_best[key] = (m, m.precision)
        for (row, col), (best, _) in cell_to_best.items():
            fill = PatternFill(
                start_color=colors[best.pattern],
                end_color=colors[best.pattern],
                fill_type='solid',
            )
            cell = worksheet.cell(row=row + 1, column=col + 1)
            cell.fill = fill
            cell.border = border

        grouped: dict[tuple[int, int], list[NMatch]] = {}
        for m in matches:
            if not m.box:
                continue
            pos = (m.box[0], m.box[1])
            grouped.setdefault(pos, []).append(m)

        for (col, row), group in grouped.items():
            lines = []
            for m in sorted(group, key=lambda x: (-(x.box[2] - x.box[0]) * (x.box[3] - x.box[1]), -x.precision)):
                w, h = m.box[2] - m.box[0], m.box[3] - m.box[1]
                lines.append(f'{m.pattern}: {w}x{h}, точность {m.precision:.2f}')
            try:
                worksheet.cell(row=row + 1, column=col + 1).comment = Comment(
                    text='\n'.join(lines),
                    author='Engine',
                )
            except (AttributeError, OSError):
                pass

        workbook.save(self.output_dir / 'patterns.xlsx')

    def _resolve_colors_for_names(self, names: list[str]) -> Mapping[str, str]:
        palette_cycle = list(self.palette) or list(DEFAULT_COLOR_PALETTE)
        color_map: dict[str, str] = {}
        for index, name in enumerate(names):
            color_map[name] = WaveDebugExporter._normalize_color(
                palette_cycle[index % len(palette_cycle)],
            )
        return color_map

    @staticmethod
    def _grid_supports_excel(grid: Grid | None) -> bool:
        return WaveDebugExporter._grid_supports_excel(grid)


def _box_dict(box: RectT) -> Mapping[str, int]:
    left, top, right, bottom = box
    return {
        'left': left,
        'top': top,
        'right': right,
        'bottom': bottom,
        'width': right - left,
        'height': bottom - top,
    }


def _serialize_nmatch(m: NMatch) -> Mapping:
    return {
        'pattern': m.pattern,
        'precision': m.precision,
        'box': _box_dict(m.box),
        'text': m.text,
    }