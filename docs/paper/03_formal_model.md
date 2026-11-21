# 3. Формальная модель / Formal model

Расширенное изложение семантики — [../grammar_semantics.md](../grammar_semantics.md); здесь — определения,
на которые опираются утверждения раздела [05](05_theoretical_results.md).

## 3.1. Документ

**Сетка** `G` — прямоугольная таблица; **линии сетки** — целые координаты `0..W` по x и `0..H` по y.
**Блок** — прямоугольник ячеек (одна ячейка или объединение) с текстом `text(β)`. **Рамка** — четвёрка
`B = (l, t, r, b)` линий сетки, `l < r`, `t < b`; это два интервала `X(B) = [l, r]`, `Y(B) = [t, b]`.
Ширина `w(B) = r − l`, высота `h(B) = b − t` — числа клеток. Рамки пересекаются, если пересекаются оба
открытых интервала.

**Лексический классификатор** `κ : text → {(τ, c)}` сопоставляет тексту типы ячеек `τ ∈ T` с уверенностью
`c ∈ (0, 1]`; тип задаётся набором регулярных выражений с уверенностями, а также `priority` и `except`.

## 3.2. Паттерны

Грамматика — конечное множество именованных **паттернов** `P` с корнем `R`. Вид паттерна:

| вид | параметры | смысл |
|---|---|---|
| `cell(τ, size)` | тип ячейки, допустимые размеры | блок, текст которого распознан как `τ` |
| `area(C, N)` | компоненты `C`, сеть ограничений `N` | прямоугольник из согласованных компонентов |
| `array(Q, dir, n, gap, align)` | паттерн элемента, направление, число элементов, зазор, выравнивание | цепочка элементов `Q` |
| `alt(P₁…Pₖ)` | альтернативы | объединение разборов альтернатив (без собственной геометрии) |

**Компонент** `c ∈ C` — `(имя, паттерн P_c, роль, кратность, вес w_c, порог точности)`. Роли: `inner` (входит в
рамку родителя), `outer` (контекст, расположен снаружи), `require` / `forbid` (предикат контекста: обязан / не
должен существовать). Кратность `0..k` разворачивается в `k` необязательных компонентов с сохранением порядка.

### Сеть ограничений

Для каждого паттерна `area` переменные — рёбра: `this.l, this.r` и `c.l, c.r` по оси x (аналогично
`this.t, this.b, c.t, c.b` по y). Все геометрические условия языка — `location` (padding/margin),
`size`, `gap`, `relations` (`A.e ⋈ B.e ± k`, `A.e − B.e ∈ [a, b]`), выравнивание — записываются как
**разностные ограничения**

```
x_i − x_j ∈ [lo, hi]            (lo, hi ∈ ℤ ∪ {±∞}),
```

то есть каждый паттерн порождает две независимые сети `N_P^x`, `N_P^y` (Simple Temporal Networks, STN [Dechter1991]).
Базовые отношения Аллена между интервалами компонентов по оси — конъюнкции таких ограничений с константами
`0, ±1`; выпуклые условия «расстояние лежит в диапазоне» — тоже. Невыпуклые условия (дизъюнкции) в язык не
входят сознательно.

### Согласованное совпадение

**Совпадение** `m = (P, B, ρ)`: рамка `B` и отображение `ρ : C → Match ∪ {⊥}`. Совпадение `m` паттерна `area(C, N)`
в документе `G` **согласовано**, если:

1. для каждого обязательного `c`: `ρ(c)` — согласованное совпадение паттерна `P_c` (или любой из его
   альтернатив) с точностью не ниже порога компонента;
2. значения `x(c.e)`, взятые из рамок `ρ(c)`, и `x(this.e)`, взятые из `B`, удовлетворяют `N_P^x` и `N_P^y`
   (проверка точная, не только по окнам);
3. `B` — объемлющий прямоугольник рамок всех присутствующих `inner`-компонентов (если рамка однозначно
   задана контекстом — например, `padding-top: 0` к внешнему компоненту и фиксированная высота — `B` берётся из него);
4. для каждого необязательного `c` `ρ(c) ≠ ⊥` тогда и только тогда, когда существует кандидат, согласованный с
   сетью, расширенной компонентом `c`; из нескольких выбирается лучший (по точности, затем по площади);
5. для каждого `forbid`-компонента **не** существует кандидата, согласованного с сетью, расширенной им;
6. внутренние компоненты не пересекаются (если их паттерны не объявлены допускающими наложение), а компоненты
   одной группы кратности идут в заданном порядке.

Для `cell(τ, size)`: блок `β`, где `κ(text(β)) ∋ (τ, c)` с `c ≥ порога`, и `w, h` лежат в `size`.
Для `array`: цепочка согласованных совпадений `Q` вдоль `dir` с заданным числом элементов, зазором и выравниванием;
режимы `row/column/auto/fill` и разбиение слишком крупных цепочек на блоки максимального размера (`allow_breakdown`).
Для `alt`: объединение множеств совпадений альтернатив.

**Точность** совпадения:
`prec(m) = conf(P) · Σ_{c присутствует} w_c · prec(ρ(c)) / Σ_{c ∈ C, роль ≠ forbid} max(w_c, 0)`.

### Семантика

> `⟦P⟧(G)` — **множество всех согласованных совпадений** `P` в `G`.

Семантика не упоминает порядок записи компонентов, порядок обхода и «жадные» отсечения. Единственные явные
ограничения полноты — параметры `max_parses_per_box` (число разборов одной рамки) и `max_matches_per_pattern`
(предохранитель), оба видимы в отчёте движка.

## 3.3. Политика выбора

**Политика** — отдельная функция выбора `Sel : 2^{Match} → 2^{Match}` с `Sel(S) ⊆ S`:

* `priority`, `prefer` — предпочтение между альтернативами точки выбора;
* `overlap ∈ {none, full, partial}` (+ метрика и порядок) — разрешение накладок кандидатов одного паттерна;
* `confidence`, `precision_threshold`, `cost` — оценка качества и глобальный выбор;
* корень: по одному (лучшему) разбору на рамку и усечение до `count_in_document.stop`.

Политика не входит в определение `⟦P⟧`: при нейтральной политике результат равен `⟦P⟧`. При непустой политике
выбор применяется **уровнево** — к множеству совпадений паттерна в момент, когда оно используется как множество
кандидатов (для компонента родителя или для корня): `cand(P) = Sel_P(⟦P⟧)`, а `⟦P'⟧` родителя определяется по
`cand` его компонентов. Это функция только пары «структура, политика» и не зависит от порядка записи компонентов
и способа поиска. Политику можно вынести из паттернов в отдельный раздел `policies:` — структура остаётся чистой.

## 3.4. Лексический слой

Два типа `τ₁, τ₂` **пересекаются**, если существует строка `s`, для которой `κ(s)` уверенно содержит оба.
Пересечение разрешается явно (`priority`, `except`), а не вручную написанными опережающими проверками внутри
регулярных выражений. Паттерн типа **затенён**, если любая строка, подходящая ему, подходит более уверенному
паттерну того же типа.

## 3.5. Поверхностный синтаксис

Пример (отчёт: заголовок и столбец полей «Подпись: значение»; полный файл —
[tests/test_data/v2_demo_grammar.yml](../../tests/test_data/v2_demo_grammar.yml)):

```yaml
templates:
  field:                                     # один шаблон вместо копипасты
    name: 'field_${kind}'
    params: {kind: [text, number]}
    body:
      kind: area
      inner: {caption: {pattern: caption}, value: {pattern: '${kind}_value'}}
      relations:                             # вместо «опорных линий»
        - caption.top == value.top
        - caption.bottom == value.bottom
        - value.left == caption.right
      forbid:                                # предикат контекста вместо отрицательного веса
        glued_caption: {pattern: caption, location: {margin-left: 0}}
patterns:
  report:
    kind: area
    root: true
    inner:
      title: {pattern: heading}
      body:  {pattern: fields}
      remark: {pattern: note, count: 0..2}   # квантор
    relations: [title.bottom <= body.top, title.left == body.left, body.bottom <= remark.top]
  field:  {kind: alt, one_of: [field_text, field_number]}
  fields: {kind: array, item_pattern: field, direction: column, item_count: 1+, gap: 0, align: start}
policies:
  field_number: {confidence: 0.95}
```

---

## 3.6. Key definitions (EN)

*Grid and boxes.* A grid has integer grid lines; a block is a rectangle of cells with text; a box is
`(l, t, r, b)` and equals a pair of intervals `[l, r] × [t, b]`.

*Patterns.* A grammar is a finite set of named patterns of kinds `cell(τ, size)`, `area(C, N)`,
`array(Q, dir, n, gap, align)`, `alt(P₁…Pₖ)`. A component has a role (`inner`, `outer`, `require`, `forbid`), a
multiplicity (expanded into optional components), a weight and a precision threshold.

*Constraint networks.* Every geometric condition (padding/margin, size, gap, relations, alignment) is a difference
constraint `x_i − x_j ∈ [lo, hi]` over box edges. Each area pattern therefore induces two independent
Simple Temporal Networks, `N^x` and `N^y`. Non-convex (disjunctive) conditions are deliberately excluded.

*Semantics.* `⟦P⟧(G)` is the set of **all consistent matches**: children are consistent matches of component
patterns, edge values satisfy both networks exactly, the box is the bounding rectangle of present inner components (or
pinned by context), optional components are present iff a consistent candidate exists, forbidden components have no
consistent candidate, inner siblings do not overlap.

*Policy.* Selection `Sel(S) ⊆ S` (priority, prefer, overlap resolution, confidence, root truncation) is a separate
layer: with the neutral policy the result is `⟦P⟧`; otherwise it is applied level-wise to candidate sets
(`cand(P) = Sel_P(⟦P⟧)`) and depends only on the pair (structure, policy), not on the order in which the structure is written.
