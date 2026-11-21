"""Замеры для материалов научной статьи (`docs/paper/`).

Запуск (из корня проекта)::

    set PYTHONPATH=src && uv run python scripts/paper_benchmark.py --limit 30 --timeout 300

Что измеряется (результаты — в `docs/paper/results/`):

* `ablation.csv`   — время и стоимость поиска движка на реальных листах для конфигураций абляции
                     (full / no_windows / no_order / no_index / naive), совпадение множества разборов с full;
* `scaling.csv`    — то же на синтетических отчётах растущего размера (демо-грамматика);
* `diagnostics.csv`— статический анализ грамматик: время этапов, счётчики диагностик по кодам;
* `fuzz.csv`       — самопроверка порождением таблиц: прошло / расхождений / не удалось породить;
* `summary.md`     — сводные таблицы в Markdown.

Каждый прогон движка выполняется в отдельном процессе с тайм-аутом (воркер: `--worker`).
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import random
import statistics
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'src'))

CONFIGS: dict[str, dict] = {
    'full': {},
    'no_windows': dict(use_windows=False),
    'no_order': dict(use_order=False),
    'no_index': dict(use_index=False),
    'naive': dict(use_windows=False, use_order=False, use_index=False),
}
MAIN_GRAMMAR = ROOT / 'cnf' / 'grammar_root.yml'
DEMO_GRAMMAR = ROOT / 'tests' / 'test_data' / 'v2_demo_grammar.yml'
OUT = ROOT / 'docs' / 'paper' / 'results'


# ------------------------------------------------------------------------------------------------ воркер

def signature(res) -> str:
    items = sorted((name, m.box, round(m.precision, 6)) for name, ms in res.matches.items() for m in ms)
    roots = sorted(m.box for m in res.roots)
    return hashlib.sha1(json.dumps([items, roots]).encode()).hexdigest()[:12]


def worker(grammar: str, grid_path: str, config: str, synthetic: int) -> None:
    from vstuxls.grammar2d.compiler import compile_grammar
    from vstuxls.grammar2d.compiler.diff import load_grid
    from vstuxls.grammar2d.compiler.engine import Engine

    ir = compile_grammar(grammar, lexical=False, ambiguity=False, geometry=False).ir
    if synthetic:
        from vstuxls.converters.text import TxtGrid
        def caption(i: int) -> str:  # уникальные подписи вида `Kabc:` (только буквы)
            s, k = '', i
            for _ in range(3):
                s, k = chr(97 + k % 26) + s, k // 26
            return 'K' + s + ':'

        rows = '\n'.join(f'{caption(i)}\t' + ('abc' if i % 2 else str(i * 7 + 1)) for i in range(synthetic))
        grid = TxtGrid('TITLE\n' + rows + '\n')
    else:
        grid = load_grid(grid_path)
    eng = Engine(ir, strict_cell_size=bool(synthetic), **CONFIGS[config])
    spent = {'classify': 0.0}
    orig = eng._classify

    def timed(g):
        t = time.perf_counter()
        orig(g)
        spent['classify'] += time.perf_counter() - t

    eng._classify = timed  # type: ignore[method-assign]
    t0 = time.perf_counter()
    res = eng.run(grid)
    total = time.perf_counter() - t0
    view = grid.get_view()
    print('RESULT ' + json.dumps(dict(
        total=total, classify=spent['classify'], search=total - spent['classify'],
        roots=len(res.roots), matches=sum(len(v) for v in res.matches.values()),
        visited=eng.stats['visited'], finished=eng.stats['finished'], space=eng.stats['space'], sig=signature(res),
        cells=len(res.cells), grid=f'{view.right - view.left}x{view.bottom - view.top}',
    )))


def run_one(grammar: Path, grid: str, config: str, timeout: float, synthetic: int = 0) -> dict:
    cmd = [sys.executable, str(Path(__file__).resolve()), '--worker', '--grammar', str(grammar),
           '--file', grid, '--config', config, '--synthetic', str(synthetic)]
    env = dict(os.environ, PYTHONPATH=str(ROOT / 'src'), PYTHONIOENCODING='utf-8')
    t0 = time.perf_counter()
    try:
        cp = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=env, encoding='utf-8')
    except subprocess.TimeoutExpired:
        return dict(status='timeout', wall=time.perf_counter() - t0)
    for line in cp.stdout.splitlines():
        if line.startswith('RESULT '):
            d = json.loads(line[7:])
            d.update(status='ok', wall=time.perf_counter() - t0)
            return d
    return dict(status='error', wall=time.perf_counter() - t0, err=(cp.stderr or '')[-300:])


# ------------------------------------------------------------------------------------------------ корпус

def corpus(limit: int, seed: int) -> list[Path]:
    own = sorted((ROOT / 'tests' / 'test_data').glob('ФЭВТ 3 курс 2026 mini.xlsx'))
    own += sorted(p for p in (ROOT / 'tests' / 'test_data').glob('ОН_*.xlsx'))
    mats = sorted((ROOT / 'materials').rglob('*.xlsx')) if (ROOT / 'materials').exists() else []
    mats = [p for p in mats if not p.name.startswith('~$')]
    rng = random.Random(seed)
    rng.shuffle(mats)
    out = own + mats
    return out[:limit]


def write_csv(path: Path, rows: list[dict], fields: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction='ignore')
        w.writeheader()
        w.writerows(rows)


def read_csv(path: Path) -> list[dict]:
    """Читает CSV, восстанавливая числа и булевы значения."""
    def conv(v: str):
        if v in ('True', 'False'):
            return v == 'True'
        if v == '':
            return None
        for t in (int, float):
            try:
                return t(v)
            except ValueError:
                pass
        return v

    with path.open(encoding='utf-8', newline='') as f:
        return [{k: conv(v) for k, v in row.items()} for row in csv.DictReader(f)]


def fmt(x, nd=2) -> str:
    return '—' if x is None else (f'{x:.{nd}f}' if isinstance(x, float) else str(x))


def md_table(headers: list[str], rows: list[list]) -> str:
    lines = ['| ' + ' | '.join(headers) + ' |', '|' + '|'.join(['---'] * len(headers)) + '|']
    lines += ['| ' + ' | '.join(str(c) for c in r) + ' |' for r in rows]
    return '\n'.join(lines)


# ------------------------------------------------------------------------------------------------ абляция

def bench_ablation(files: list[Path], timeout: float, configs: list[str]) -> list[dict]:
    rows = []
    for f in files:
        ref = None
        no_windows_status = None
        for cfg in configs:
            if cfg == 'naive' and no_windows_status == 'timeout':
                # naive строго не быстрее no_windows (те же отключения + ещё два): повторять тайм-аут незачем
                r = dict(status='skipped', wall=0.0)
            else:
                r = run_one(MAIN_GRAMMAR, str(f), cfg, timeout)
            if cfg == 'no_windows':
                no_windows_status = r['status']
            if cfg == 'full' and r['status'] == 'ok':
                ref = r['sig']
            r.update(file=f.name if 'materials' not in f.parts else '/'.join(f.parts[-3:]), config=cfg,
                     same_as_full=(r.get('sig') == ref) if r['status'] == 'ok' and ref else None)
            rows.append(r)
            print(f'  {r["file"][:60]:60s} {cfg:10s} {r["status"]:7s} '
                  f'{fmt(r.get("total"))}s roots={r.get("roots")} visited={r.get("visited")}', flush=True)
            if r['status'] != 'ok' and cfg == 'full':
                break
    return rows


def bench_scaling(timeout: float, sizes: list[int], configs: list[str]) -> list[dict]:
    rows = []
    for n in sizes:
        for cfg in configs:
            r = run_one(DEMO_GRAMMAR, '', cfg, timeout, synthetic=n)
            r.update(rows_n=n, config=cfg)
            rows.append(r)
            print(f'  n={n:4d} {cfg:10s} {r["status"]:7s} {fmt(r.get("total"))}s visited={r.get("visited")}', flush=True)
    return rows


# ------------------------------------------------------------------------------------------------ диагностики

def grammar_files() -> list[Path]:
    td = ROOT / 'tests' / 'test_data'
    names = ['sea_grammar_1', 'sea_grammar_2', 'sea_grammar_6', 'sea_grammar_6.2', 'simple_grammar_2.4',
             'simple_grammar_2.5', 'simple_grammar_2.6', 'simple_grammar_2.7', 'simple_grammar_txt']
    return [MAIN_GRAMMAR] + [td / f'{n}.yml' for n in names if (td / f'{n}.yml').exists()] + [DEMO_GRAMMAR]


def bench_static() -> tuple[list[dict], list[dict]]:
    from vstuxls.grammar2d.compiler import compile_grammar
    rows, examples = [], []
    for g in grammar_files():
        stage = {}
        t = time.perf_counter()
        base = compile_grammar(g, structure=False, geometry=False, lexical=False, ambiguity=False)
        stage['load'] = time.perf_counter() - t
        for name in ('structure', 'geometry', 'lexical', 'ambiguity'):
            flags = dict(structure=False, geometry=False, lexical=False, ambiguity=False)
            flags[name] = True
            t = time.perf_counter()
            compile_grammar(g, **flags)
            stage[name] = max(0.0, time.perf_counter() - t - stage['load'])
        t = time.perf_counter()
        res = compile_grammar(g)
        total = time.perf_counter() - t
        ir = res.ir
        pats = [p for p in ir.patterns.values() if p.is_concrete]
        comps = sum(len(p.components) for p in pats)
        counts = Counter(d.code for d in res.report)
        sev = Counter(str(d.severity) for d in res.report)
        row = dict(grammar=g.name, patterns=len(pats), components=comps, cell_types=len(ir.cell_types),
                   total_s=total, **{f'{k}_s': v for k, v in stage.items()}, diagnostics=len(res.report),
                   errors=sum(1 for _ in res.report.errors), codes=json.dumps(dict(sorted(counts.items()))),
                   severities=json.dumps(dict(sev)))
        rows.append(row)
        if g == MAIN_GRAMMAR:
            seen: set[str] = set()
            for d in res.report.sorted():
                if d.code in seen:
                    continue
                seen.add(d.code)
                examples.append(dict(code=d.code, severity=str(d.severity), pattern=d.pattern or '',
                                     message=d.message, witness=d.witness or ''))
        print(f'  {g.name:30s} patterns={len(pats):3d} diag={len(res.report):4d} total={total:.2f}s', flush=True)
        del base
    return rows, examples


# ------------------------------------------------------------------------------------------------ fuzz

def bench_fuzz(count: int, seed: int) -> list[dict]:
    from vstuxls.grammar2d.compiler import compile_grammar
    from vstuxls.grammar2d.compiler.fuzz import Fuzzer, check_case, generate_case
    rows = []
    jobs = [(DEMO_GRAMMAR, ['report', 'field_text', 'field_number']),
            (ROOT / 'tests' / 'test_data' / 'simple_grammar_2.5.yml', [None]),
            (ROOT / 'tests' / 'test_data' / 'simple_grammar_txt.yml', [None]),
            (MAIN_GRAMMAR, ['day_datetime', 'groups_header', 'month_day', 'weeks_calendar',
                            'lesson_frame_1_group_2h_assumed'])]
    for g, pats in jobs:
        ir = compile_grammar(g, lexical=False, ambiguity=False, geometry=False).ir
        for pat in pats:
            target = pat or ir.root_name
            if not target or target not in ir:
                continue
            fz = Fuzzer(ir, random.Random(seed))
            ok = failed = ungen = 0
            t = time.perf_counter()
            for i in range(count):
                case = generate_case(ir, target, seed * 100003 + i, fuzzer=fz)
                if case is None:
                    ungen += 1
                elif check_case(ir, case):
                    failed += 1
                else:
                    ok += 1
            rows.append(dict(grammar=g.name, pattern=target, count=count, ok=ok, failed=failed,
                             ungenerated=ungen, seconds=time.perf_counter() - t))
            print(f'  {g.name:28s} {target:34s} ok={ok} failed={failed} ungenerated={ungen}', flush=True)
    return rows


# ------------------------------------------------------------------------------------------------ сводка

def summarize(abl, scal, stat, examples, fz, meta, timeout: float = 60.0) -> str:
    out = ['# Результаты замеров', '',
           f'Сгенерировано `scripts/paper_benchmark.py` ({time.strftime("%Y-%m-%d %H:%M")}). '
           f'Параметры: {meta}.', '']
    # абляция
    out += ['## Абляция плана поиска на реальных листах', '']
    files = sorted({r['file'] for r in abl})
    cfgs = [c for c in CONFIGS if any(r['config'] == c for r in abl)]
    by = {(r['file'], r['config']): r for r in abl}
    rows = []
    for f in files:
        full = by.get((f, 'full'), {})
        row = [f, full.get('grid', '—'), full.get('cells', '—'), fmt(full.get('visited'), 0),
               f'{full["space"]:.2e}' if 'space' in full else '—']
        for c in cfgs:
            r = by.get((f, c))
            if r is None:
                row.append('—')
            elif r['status'] != 'ok':
                row.append(r['status'])
            else:
                mark = '' if r.get('same_as_full') in (True, None) else ' ≠'
                row.append(f'{r["total"]:.2f}{mark}')
        rows.append(row)
    out += [md_table(['файл', 'сетка', 'ячеек', 'просмотрено (full)', 'пространство без отсечения'] +
                     [f'{c}, с' for c in cfgs], rows), '',
            '«Пространство без отсечения» — сумма по паттернам-областям произведений чисел кандидатов компонентов '
            '(размер перебора без окон); «просмотрено» — сколько кандидатов реально перебрал план full.', '']
    ok_files = [f for f in files if by.get((f, 'full'), {}).get('status') == 'ok']
    out += [f'Файлов: {len(files)}, успешно в конфигурации full: {len(ok_files)}.', '']
    summ = []
    for c in cfgs:
        rs = [by[(f, c)] for f in ok_files if (f, c) in by]
        oks = [r for r in rs if r['status'] == 'ok']
        # 'skipped' у naive — не запускался, т.к. no_windows (подмножество отключений) уже превысил тайм-аут
        to = sum(1 for r in rs if r['status'] in ('timeout', 'skipped'))
        er = sum(1 for r in rs if r['status'] == 'error')
        eq = sum(1 for r in oks if r.get('same_as_full') is True)
        sp = []
        for r in oks:
            fr = by[(r['file'], 'full')]
            if fr['search'] > 0:
                sp.append(r['search'] / fr['search'])
        vis = [r['visited'] for r in oks]
        # нижняя оценка по всем файлам: завершившиеся — фактическое отношение, тайм-ауты — (timeout − 5 с) / full
        lb = []
        for f in ok_files:
            r = by.get((f, c))
            fr = by[(f, 'full')]
            if r is None or fr['total'] <= 0:
                continue
            if r['status'] == 'ok' and fr['search'] > 0:
                lb.append(r['search'] / fr['search'])
            elif r['status'] in ('timeout', 'skipped'):
                lb.append(max(timeout - 5.0, 0.0) / fr['total'])
        summ.append([c, len(oks), to, er, f'{eq}/{len(oks)}',
                     fmt(statistics.median(sp)) if sp else '—', fmt(max(sp)) if sp else '—',
                     (f'≥ {statistics.median(lb):.1f}' if to else fmt(statistics.median(lb))) if lb else '—',
                     fmt(statistics.median(vis), 0) if vis else '—'])
    out += [md_table(['конфигурация', 'завершилось', 'тайм-аут', 'ошибка', 'тот же результат',
                      'медиана замедления (×), завершившиеся', 'макс. (×), завершившиеся',
                      'медиана замедления (×), нижняя оценка по всем файлам', 'медиана просмотренных кандидатов'],
                     summ), '',
            'Замедление считается по времени поиска (без классификации ячеек, одинаковой во всех конфигурациях). '
            'Тайм-ауты — цензурированные наблюдения: в колонке «нижняя оценка по всем файлам» для них берётся '
            f'`(timeout − 5 с) / время full` (timeout = {timeout:g} с; 5 с — запас на запуск процесса). '
            'Конфигурация `naive` не запускалась там, где `no_windows` (её подмножество отключений) уже превысила '
            'тайм-аут; такие файлы учтены в колонке «тайм-аут» как нижняя оценка.', '']
    prune = [by[(f, 'full')]['space'] / by[(f, 'full')]['visited'] for f in ok_files
             if by[(f, 'full')].get('visited')]
    if prune:
        out += [f'Коэффициент отсечения (пространство без отсечения / просмотрено в full): медиана '
                f'{statistics.median(prune):.1e}, минимум {min(prune):.1e}, максимум {max(prune):.1e}.', '']
    # масштабирование
    out += ['## Масштабирование на синтетических отчётах', '']
    ns = sorted({r['rows_n'] for r in scal})
    sb = {(r['rows_n'], r['config']): r for r in scal}
    sc = [c for c in CONFIGS if any(r['config'] == c for r in scal)]
    rows = [[n] + [fmt(sb[(n, c)].get('search'), 3) if sb[(n, c)]['status'] == 'ok' else sb[(n, c)]['status']
                   for c in sc] + [sb[(n, 'full')].get('visited', '—'), sb[(n, 'naive')].get('visited', '—')
                                    if (n, 'naive') in sb else '—'] for n in ns]
    out += [md_table(['строк в отчёте'] + [f'{c}, с' for c in sc] + ['просмотрено full', 'просмотрено naive'], rows), '']
    # диагностики
    out += ['## Статический анализ грамматик', '']
    rows = [[r['grammar'], r['patterns'], r['components'], fmt(r['load_s']), fmt(r['structure_s']),
             fmt(r['geometry_s']), fmt(r['lexical_s']), fmt(r['ambiguity_s']), fmt(r['total_s']),
             r['diagnostics'], r['errors']] for r in stat]
    out += [md_table(['грамматика', 'паттернов', 'компонентов', 'загрузка, с', 'структура, с', 'геометрия, с',
                      'лексика, с', 'неоднозначность, с', 'всего, с', 'диагностик', 'ошибок'], rows), '']
    out += ['Диагностики по кодам:', '']
    out += [md_table(['грамматика', 'коды'], [[r['grammar'], r['codes']] for r in stat]), '']
    out += ['### Примеры диагностик на основной грамматике (по одной на код)', '']
    out += [md_table(['код', 'серьёзность', 'паттерн', 'сообщение', 'свидетель'],
                     [[e['code'], e['severity'], e['pattern'] or '', str(e['message']).replace('|', '\\|')[:160],
                       str(e['witness'] or '').replace('|', '\\|')[:80]] for e in examples]), '']
    # fuzz
    out += ['## Самопроверка порождением таблиц (fuzz)', '']
    out += [md_table(['грамматика', 'паттерн', 'попыток', 'прошло', 'расхождений', 'не порождено', 'время, с'],
                     [[r['grammar'], r['pattern'], r['count'], r['ok'], r['failed'], r['ungenerated'],
                       fmt(r['seconds'])] for r in fz]), '']
    return '\n'.join(out)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument('--worker', action='store_true')
    ap.add_argument('--grammar')
    ap.add_argument('--file', default='')
    ap.add_argument('--config', default='full')
    ap.add_argument('--synthetic', type=int, default=0)
    ap.add_argument('--limit', type=int, default=30, help='число xlsx в корпусе')
    ap.add_argument('--timeout', type=float, default=300)
    ap.add_argument('--seed', type=int, default=0)
    ap.add_argument('--fuzz-count', type=int, default=10)
    ap.add_argument('--sizes', default='8,16,32,64,128,256,512')
    ap.add_argument('--skip', default='', help='пропустить части: ablation,scaling,static,fuzz')
    ap.add_argument('--from-csv', action='store_true', help='только пересобрать summary.md из CSV')
    a = ap.parse_args()
    if a.worker:
        worker(a.grammar, a.file, a.config, a.synthetic)
        return
    skip = set(filter(None, a.skip.split(',')))
    OUT.mkdir(parents=True, exist_ok=True)
    if a.from_csv:  # пересобрать summary.md из сохранённых CSV (без повторных замеров)
        meta = f'limit={a.limit}, timeout={a.timeout}s, seed={a.seed}, fuzz-count={a.fuzz_count}, sizes={a.sizes}'
        (OUT / 'summary.md').write_text(summarize(
            read_csv(OUT / 'ablation.csv'), read_csv(OUT / 'scaling.csv'), read_csv(OUT / 'diagnostics.csv'),
            read_csv(OUT / 'diagnostic_examples.csv'), read_csv(OUT / 'fuzz.csv'), meta, a.timeout), encoding='utf-8')
        print('summary.md rewritten from CSV')
        return
    abl: list[dict] = []
    scal: list[dict] = []
    stat: list[dict] = []
    examples: list[dict] = []
    fz: list[dict] = []
    cfgs = list(CONFIGS)
    if 'ablation' not in skip:
        print('== ablation')
        abl = bench_ablation(corpus(a.limit, a.seed), a.timeout, cfgs)
        write_csv(OUT / 'ablation.csv', abl, ['file', 'config', 'status', 'grid', 'cells', 'total', 'classify',
                                                'search', 'roots', 'matches', 'visited', 'finished', 'space', 'same_as_full', 'sig'])
    if 'scaling' not in skip:
        print('== scaling')
        scal = bench_scaling(a.timeout, [int(x) for x in a.sizes.split(',')], cfgs)
        write_csv(OUT / 'scaling.csv', scal, ['rows_n', 'config', 'status', 'total', 'classify', 'search',
                                                'roots', 'matches', 'visited', 'finished', 'sig'])
    if 'static' not in skip:
        print('== static')
        stat, examples = bench_static()
        write_csv(OUT / 'diagnostics.csv', stat, list(stat[0]))
        write_csv(OUT / 'diagnostic_examples.csv', examples, ['code', 'severity', 'pattern', 'message', 'witness'])
    if 'fuzz' not in skip:
        print('== fuzz')
        fz = bench_fuzz(a.fuzz_count, a.seed)
        write_csv(OUT / 'fuzz.csv', fz, ['grammar', 'pattern', 'count', 'ok', 'failed', 'ungenerated', 'seconds'])
    meta = f'limit={a.limit}, timeout={a.timeout}s, seed={a.seed}, fuzz-count={a.fuzz_count}, sizes={a.sizes}'
    if abl and scal and stat and fz:
        (OUT / 'summary.md').write_text(summarize(abl, scal, stat, examples, fz, meta, a.timeout), encoding='utf-8')
        print('summary.md written')


if __name__ == '__main__':
    main()
