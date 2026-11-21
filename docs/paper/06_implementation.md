# 6. Реализация / Implementation

Реализация — пакет `vstuxls.grammar2d.compiler` (Python, ≈4.9 тыс. строк с комментариями в 18 модулях) в проекте
`vstu_xls`; тесты — `tests/test_grammar_compiler.py`; замеры — `scripts/paper_benchmark.py`.

## 6.1. Архитектура

```mermaid
flowchart TB
  subgraph front [Front end]
    src[source.py: YAML с позициями]
    tpl[templates.py: шаблоны, count, relations]
    fe[frontend.py: сборка IR]
  end
  subgraph analysis [Static analysis]
    lint[lint.py: структура G...]
    stn[stn.py: STN, замыкание]
    geo[geometry.py: GEO...]
    lex[celltypes.py: LEX...]
    amb[ambiguity.py: AMB, POL]
  end
  subgraph exec [Execution]
    pl[planner.py: окна, порядок, индекс]
    en[engine.py: поиск]
    se[selection.py: политика]
  end
  subgraph tools [Tools]
    fz[fuzz.py: генератор тестов]
    df[diff.py: сверка двух реализаций]
    cl[cli.py: check/explain/policies/match/fuzz/diff]
  end
  src --> fe
  tpl --> fe
  fe --> lint
  fe --> geo
  stn --> geo
  fe --> lex
  geo --> amb
  lex --> amb
  geo --> pl
  pl --> en
  en --> se
  fe --> fz
  fz --> en
```

| Модуль | Строк | Роль |
|---|---:|---|
| `source.py`, `diagnostics.py` | 70 + 205 | YAML с позициями; 39 кодов диагностик, форматирование, JSON |
| `frontend.py`, `templates.py`, `ir.py` | 729 + 179 + 415 | YAML → IR, десугаринг, неизменяемое IR |
| `lint.py` | 330 | структурные проверки (SCC, продуктивность, достижимость) |
| `stn.py`, `geometry.py` | 178 + 374 | STN, замыкание, анализ размеров и расположений |
| `celltypes.py` | 336 | порождение свидетелей из регулярок, пересечения, затенение |
| `ambiguity.py` | 198 | неоднозначность альтернатив и политика |
| `planner.py`, `engine.py`, `selection.py` | 210 + 677 + 181 | окна, порядок, индекс; поиск; выбор |
| `fuzz.py` | 540 | порождение таблиц и самопроверка |
| `diff.py`, `cli.py` | 116 + 134 | сверка с независимой реализацией (исходный матчер проекта), командная строка |

## 6.2. Диагностики

Каждая диагностика — код, серьёзность (`ERROR/WARNING/INFO`), положение `файл:строка`, подсказка и, где возможно,
**свидетель** (цепочка ограничений отрицательного цикла или строка, распознаваемая двумя типами). Коды сгруппированы:

| Группа | Коды | Содержание |
|---|---|---|
| структура | `G001–G020` | ссылки, циклы, недостижимость, непродуктивность, ключи, шаблоны, импорт |
| геометрия | `GEO001–GEO006` | противоречие (`GEO001`), сужение/избыточность (`GEO002/3`), размеры массива, вычисленные размеры |
| лексика | `LEX001–LEX005` | общая строка двух типов, затенённый паттерн, непригодный пример |
| неоднозначность | `AMB001–AMB002` | альтернативы без правила выбора / с правилом |
| политика | `POL001–POL005` | отключённая фильтрация, неизвестные ссылки, отрицательные веса вместо `forbid`, циклы `prefer` |
| покрытие | `COV001` | непокрытые непустые ячейки |

## 6.3. Командный интерфейс

```
vstuxls-grammar check    G.yml [--json] [--strict] [--min-severity S] [--no-geometry --no-lexical --no-ambiguity]
vstuxls-grammar explain  G.yml PATTERN      # вычисленные размеры, окна, порядок соединения
vstuxls-grammar policies G.yml              # какая политика выбора действует для каждого паттерна
vstuxls-grammar match    G.yml table.xlsx   # движок на таблице
vstuxls-grammar diff     G.yml table.xlsx   # сверка с независимой реализацией
vstuxls-grammar fuzz     G.yml [--pattern P --count N --seed S]
```

## 6.4. Проверка корректности самой реализации

* **Модульные тесты** (`unittest`): STN (цикл, замыкание), линтер, геометрия, лексика, неоднозначность, фронтенд,
  движок на демонстрационной грамматике, сверка с независимой реализацией, порождение таблиц, CLI,
  **эквивалентность конфигураций плана** (окна/порядок/индекс) на демонстрационной грамматике и реальном листе.
* **Дифференциальное тестирование** против исходной (эвристической) реализации проекта на корпусе
  `tests/test_data` — используется как независимый источник ожидаемых корней; различия классифицируются, а не
  скрываются (`diff`).
* **Порождение таблиц** как оракул (раздел 4.8).

## 6.5. Воспроизведение

```
set PYTHONPATH=src && uv run python scripts/paper_benchmark.py --limit 20 --timeout 60 --fuzz-count 10
uv run python scripts/bib_to_md.py
cd tests && uv run python -m unittest test_grammar_compiler test_grammar
```

Результаты — `docs/paper/results/*.csv`, `summary.md`.
