# Аннотация / Abstract

## Русский

**Название (рабочее).** Компиляция двумерных грамматик документов с объединёнными ячейками: статический анализ
разностных ограничений и план поиска.

Во многих документах (формы, отчёты, ведомости, шаблоны, календарные сетки) смысл закодирован расположением блоков в
сетке. Описания таких структур, как и описания в PEG, lex и yacc, на практике пишутся «под исполнитель»: порядок
проверок и приоритеты становятся частью смысла, противоречия обнаруживаются лишь запуском на данных, а двумерные
грамматики не имеют аналога статического анализа и компиляции. Мы предлагаем язык описания двумерных структур, в
котором образец — система разностных ограничений над координатами рёбер блоков плюс лексические типы ячеек,
а смысл — множество всех согласованных разборов; политика выбора вынесена в отдельный слой. Каждый образец порождает две
сети простых временных ограничений (по осям x и y): отрицательный цикл даёт противоречие с контрпримером, замыкание —
неявные границы и избыточность, а те же замыкания задают окна поиска и порядок соединения компонентов. Доказано,
что анализ противоречий корректен (но неполон из-за семантики рамки), что окна — точное отсечение для парных
ограничений и что множество разборов не зависит от плана. На 20 реальных листах электронных таблиц план поиска
обрабатывает лист за 0.08–3.9 с, а наивная интерпретация той же грамматики превышает 60 с на 18 из 20 листов
(нижняя оценка медианного замедления — 64×; медианный коэффициент отсечения — 10⁶); на синтетических отчётах план
просматривает линейное число кандидатов против квадратичного. Статический анализ рабочей грамматики из 58 паттернов
занимает 0.94 с и находит паттерн, который не может совпасть ни в одном документе. Генератор порождает из грамматики
тестовые таблицы для самопроверки движка (80 таблиц, расхождений нет). Приведён план доказательных экспериментов
(мутационный анализ диагностик, эталонный оракул, исследование авторства).

**Ключевые слова:** двумерные грамматики, электронные таблицы, объединённые ячейки, сети простых временных
ограничений, статический анализ, компиляция плана поиска, разрешение неоднозначности, грамматико-управляемое тестирование.

## English

**Working title.** Compiling two-dimensional document grammars over merged-cell grids: static analysis of difference
constraints and search planning.

In many documents (forms, reports, ledgers, templates, calendar grids) meaning is encoded by the layout of blocks in a
grid. Like descriptions in PEG, lex and yacc, descriptions of such structures are in practice written *for the executor*:
the order of checks and priorities become part of the meaning, contradictions surface only when running on data,
and two-dimensional grammars have no counterpart of static analysis and compilation. We propose a language for
two-dimensional structures in which a pattern is a system of difference constraints over block edge coordinates plus
lexical cell types, and the meaning is the set of all consistent parses; the selection policy is a separate layer. Each
pattern induces two Simple Temporal Networks (x and y axes): a negative cycle yields a contradiction with a witness, the
closure yields implied bounds and redundancy, and the same closures define search windows and the join order of
components. We prove that the contradiction analysis is sound (but incomplete because of the bounding-box semantics),
that windows are exact pruning for pairwise constraints, and that the set of parses does not depend on the plan.
On 20 real spreadsheets the search plan processes a sheet in 0.08–3.9 s, while the naive interpretation of the same
grammar exceeds 60 s on 18 of 20 sheets (median slowdown ≥ 64× as a lower bound; median pruning factor 10⁶); on synthetic
reports the plan visits a linear number of candidates versus a quadratic one. Static analysis of a production
grammar with 58 patterns takes 0.94 s and finds a pattern that cannot match any document. A generator produces test
tables from the grammar for engine self-checking (80 tables, no discrepancies). A plan of confirmatory experiments is
given (mutation analysis of diagnostics, a brute-force oracle, an authoring study).

**Keywords:** two-dimensional grammars, spreadsheets, merged cells, simple temporal networks, static analysis,
search planning, ambiguity resolution, grammar-based testing.
