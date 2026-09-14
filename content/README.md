# Content fixtures

`fixtures/` is the source of truth for the catalog. The Lambda artifact only ships code, so the
content is imported from here:

```bash
make seed              # local DynamoDB
make seed-production   # deployed stack (also creates the superuser)
```

Entries keep the `pk` values of the original export because `06_axis_definitions.json` and
`07_conditioner_definitions.json` reference axes and conditioners by that number. Never renumber
them; delete or add entries instead. The importer maps `pk` to the `uuid` stored in DynamoDB.

Any entry whose `name_es` starts with `[TEST` is scaffolding for the conditional logic: it is
imported but never shown to regular users.

## Files

| File | Content |
| --- | --- |
| `01_complexities.json` | Abstraction levels. `visible: false` keeps a level out of the test |
| `02_sections.json` | Thematic sections inside each level |
| `03_axes.json` | Questions (`ideology.ideologyaxis`) and the rules that gate them (`ideology.ideologyaxisconditioner`) |
| `04_conditioners.json` | Conditioners and the rules between them (`ideology.ideologyconditionerconditioner`) |
| `05_ideologies.json` | Ideology catalog |
| `06_axis_definitions.json` | Position of every ideology on every axis |
| `07_conditioner_definitions.json` | Answer of every ideology to each conditioner |
| `08_geography.json`, `09_religions.json`, `10_tags.json` | Supporting catalog |
| `11_associations.json` | Ideology ↔ tag, country, region and religion links |

## Conditional logic

A **rule** gates its owner until the referenced conditioner has one of the accepted values. The
frontend requires every rule of an owner to match (AND); the values inside a single rule are
alternatives (OR). An owner without rules is always visible.

There are two kinds of conditioners:

* **Asked**: `boolean`, `categorical` and similar types. The user answers them in the context
  section of each level.
* **Derived** (`axis_range`): never asked. They are computed from the answer to `source_axis` and
  are active when `axis_min_value < value <= axis_max_value`.

Conventions for derived contexts:

1. The name must describe the pole it gates, and the range must sit on that pole: `50..100` for
   the right label of the source axis, `-100..-50` for the left one.
2. A context is a follow-up, not a filter for a whole area: it must not gate more than 25% of the
   axes, nor more than 50% of the axes of a section.
3. Marking the source axis as *Indiferente* leaves every context derived from it inactive, so the
   follow-up questions stay hidden.

`backend/tests/test_content_fixtures.py` enforces all of this: no missing references, no cycles in
the axis ↔ conditioner graph, no axis gated by a context derived from itself, ranges that cover at
most 60% of their axis, every axis scoring against at least one ideology, and no answer profile
that is left with less than 55% of the questions.

## Ideology definitions

## Taxonomy

Every ideology carries five classification fields, editable from the panel and exposed by the API
(`GET /api/ideologies/` accepts `tipo`, `alcance`, `epoca` and `parent` as filters):

| Field | Values | Meaning |
| --- | --- | --- |
| `tipo` | doctrina, escuela, corriente, partido, movimiento, figura, régimen | What kind of entry it is |
| `alcance` | universal, nacional, regional, sectorial | Whose politics it describes |
| `epoca` | clásica, moderna, contemporánea, transhistórica | Historical period of origin |
| `estado` | vigente, histórica | Whether it still exists as a live current |
| `parent_uuid` | another ideology | Family the entry belongs to (a figure hangs from its party or doctrine) |

Figures (`figura`) and parties (`partido`) must always declare a parent, lineages cannot contain
cycles and no two ideologies may share more than 90% of their informed values: the catalog
distinguishes a doctrine such as *Socialismo* from a figure such as *Yolandismo-Sumar*, which appears
as a figure inside the socialist family.

## Flags

Every ideology has a flag in `fixtures/flags/`. The file name must be the ideology `uuid` without
dashes: the importer uploads each image to the media bucket and links it to that ideology
automatically (`Ideology/<uuid>.png`).

The original 76 flags are hand-made renders. Missing ones can be generated deterministically with
`python backend/scripts/generate_flags.py` (add `--force` to redraw existing files or `--only NAME`
for a single ideology): the script draws a waving cloth in the ideology colour with a heraldic
emblem chosen from its family, at 1024×1024 with transparent background.

Every ideology must be defined across the whole catalog: at least 85% of the complex-level axes
(`Política Compleja`) and 90% of the structural ones, with no empty section and no more than 25% of
its axes marked as indifferent. All 126 ideologies are published; the catalog is not filtered by a
minimum number of definitions any more.

Values must look like they were written by a person, not generated:

| Invariant | Target | How it is checked |
| --- | --- | --- |
| Round numbers | ≤80% multiples of 5, ~30% multiples of 10 | `test_most_values_keep_a_human_distribution` |
| Extremes | ≤6% exactly on a pole (|value| = 100) | same test |
| Intensity | mean |value| between 45 and 80 | same test |
| Margins | ≥30% asymmetric, narrower as the value approaches a pole | `test_margins_follow_the_intensity_of_the_value` |
| Coherence | no ideology contradicts itself between axes that measure the same thing at different levels | `test_twin_families_do_not_contradict_each_other` |

The axes are grouped in **twin families** (social, economic, state, religion, health, military,
labour, fiscal, territorial). Inside a family the deepest axis is the reference and the others must
share its direction; the reference is skipped when it sits near the centre (|value| < 25).

When an ideology lacks a value for an axis it inherits the value **and the margins** of the closest
defined profile on that axis; nothing is averaged or rounded afterwards. Signature values are
written by hand from the ideology's own descriptions and its doctrinal tradition, and are never
overwritten by inheritance.
