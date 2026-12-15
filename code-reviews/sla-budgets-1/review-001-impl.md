# Code review — sla-budgets-1 / стадия impl (задачи 1.1, 1.3, 2.1, 3.1)

- **Commit:** 340eb29a88773b117e6f47cf3dec9fb39960a6bb (HEAD worktree pipeline-sla-budgets-1-90a9d05a, дифф 231c224~1..340eb29)
- **Ревьюер:** pi:code-reviewer (review-code, Флоу 4)
- **Арбитры:** openspec/changes/sla-budgets-1/{design.md (D1–D9), requirements.md r1 (FR-1..FR-9, NFR-1..NFR-5), specs/{artifacts,deterministic-flow}/spec.md}, PLAN-sla-budgets-1.md
- **Дифф:** scripts/{sla_budgets.py 297, sla_prober.py 277, flow_check.py +263, factory_init.py +62}, tests/unit/test_sla_{budgets_schema,prober,gates,factory_init}.py (1156), tasks.md +14 (append-only impl-примечания)

## Вердикт: Вернуть

Один major: класс ручной ошибки ввода (unhashable `metric` в budgets.json) роняет валидатор необработанным TypeError — гейт теряет формат FLOW-ERROR, prober возвращает ложный «алертный» exit 1. Остальное качество высокое: 77/77 SLA-тестов и полный регресс 1582 passed зеленые, сценарии спеки покрыты, зоны соблюдены, блокировки 1.2/CHANGELOG корректно эскалированы.

## Замечания

| # | Уровень | Файл:строка | Замечание / рекомендация |
|---|---------|-------------|--------------------------|
| 1 | **major** | scripts/sla_budgets.py:164 (`_validate_budget`: `if metric not in METRIC_TIERS`) | `metric` типа dict/list (unhashable) из JSON вызывает `TypeError: cannot use 'dict' as a dict key` вместо проблемы в списке. Воспроизведено на коммите: (а) `flow_check.py` на репо с таким budgets.json — rc=1, но stdout БЕЗ `FLOW-ERROR`/`SLA_BUDGETS_INVALID`, traceback в stderr → нарушение MUST спеки deterministic-flow («любое несоответствие … MUST давать FLOW-ERROR SLA_BUDGETS_INVALID с перечнем проблем») и NFR-5 («ошибка с честной причиной»); (б) `sla_prober.py run/report` — exit 1, а exit 1 по D5 и докстрингу = «нарушение бюджета» (канал алертов) → ЛОЖНЫЙ SLA-алерт вместо exit 2 «невалидный вход» (нарушение MUST спеки artifacts, сценарий «Невалидный budgets.json — exit 2 без проб»). Фикс: `metric = budget.get("metric")`; проверка `isinstance(metric, str)` (или `try/except TypeError`) перед всеми `in METRIC_TIERS`/`in METRIC_TARGET_KEYS` с текстом «метрика не строка»; добавить негативную фикстуру unhashable metric в test_sla_budgets_schema.py и кейс exit 2 в test_sla_prober.py. |
| 2 | minor | scripts/flow_check.py:386 (`SLA_REVIEW_LINE_RE`) | `re.I` делает регистронезависимым и ЗНАЧЕНИЕ строки SLA (`SLA: ПРОВЕРЕНО` проходит), хотя design D6 оговаривает регистронезависимость только для ключа `SLA:`. Fail-open в значении. Рекомендация: убрать `re.I` либо ограничить им только ключ (например `^SLA:` с флагом, значения — case-sensitive). |
| 3 | minor | scripts/flow_check.py:431–439 (`sla_loadtest_problems`) | Подстрока «loadtest» ищется во всем относительном пути файла внутри tests/ (включая имена каталогов): файл tests/loadtest/scenario.py без «loadtest» в имени проходит. Спека deterministic-flow: «нет ни одного файла с loadtest в имени». Поведение шире спеки (практически безвредно — сценарий НТ в каталоге loadtest/ и есть сценарий), но либо сузить к имени файла, либо зафиксировать расширение в докстринге/спеке решением ПМ. |
| 4 | minor | scripts/sla_prober.py:216–238 (`report`, p95/p99) | Перцентили латентности считаются по всем пробам, включая неуспешные (латентность неуспешной — время до ошибки/таймаута, завышает p95/p99). Спека/дизайн семантику не уточняют — не нарушение, но зафиксируй выбор в докстринге `report` (или считай по успешным) — гайд 4.1 должен совпадать с поведением. |

Вкусовых замечаний нет: валидатор/prober/гейты соответствуют D1–D9; молчание fallback (D7), fail-closed git и missing-validator (NFR-5), актуальная итерация ревью max-NNN (совместно с `map_verdict_ok`), rotация 90 дней, exit-коды run/report — сверены со спекой.

## Проверенные Scenario

**specs/artifacts (валидатор, FR-1..FR-3, D1/D2/M-3):** валидный D1-пример → [] (`test_valid_d1_example_is_clean`); бюджет без target/null/без ключа → «target не задан» (`test_missing_target_invalid`, `test_absent_target_key_invalid`); дубликат метрики → «дубликат метрики» (`test_duplicate_metric_invalid`); availability tier=declared → невалид (`test_availability_tier_declared_invalid`); backup_rpo_h tier=drill → валид (`test_rpo_drill_is_valid`); tier probe на throughput → невалид M-3 (`test_throughput_tier_probe_invalid_m3`); битый tier → «вне перечня» (`test_broken_tier_invalid`); strict-ключи root/service/budget/probe/alerts, slug id, дубликат id, probe обязателен при tier=probe, alerts оба-или-ничего, target-границы (percent 0<x≤100, window_days int>0, ms>0) — покрыты.

**specs/deterministic-flow (гейты, FR-6..FR-9, D6/D7):** битый tier → FLOW-ERROR (`test_sla_budgets_invalid`); файл отсутствует → молчание (`test_no_budgets_file_silent`); пустой services / чужая schema + пустой services → молчание (`test_empty_services_silent`); неразбираемый JSON → FLOW-ERROR, fallback не активирует (`test_unparseable_json_flow_error`); tier=loadtest без файла → SLA_BUDGETS_INVALID, с tests/loadtest/scenario.py → PASS (`test_loadtest_without_scenario_file`, `test_loadtest_with_scenario_file_passes`); пересечение без блока ## SLA → SLA_SECTION_MISSING (`test_intersection_without_sla_block`); блок без ID затронутых бюджетов (`test_block_without_affected_budget_ids`); «конфликт» без правки budgets.json → FLOW-ERROR, с правкой → PASS (`test_conflict_without_budgets_edit`, `test_conflict_with_budgets_edit_passes`); fail-closed при недоступной базе git (`test_conflict_fail_closed_on_git_failure`); нет пересечения → no-op (`test_no_intersection_noop`); ревью без строки SLA → SLA_REVIEW_MISSING, со строкой → PASS, поздний return отменяет старую строку (max NNN), ревью отсутствует → no-op (`test_review_without_sla_line`, `test_review_with_sla_line_passes`, `test_late_return_cancels_old_sla_line`, `test_review_absent_noop`); валидатор недоступен → fail-closed (`test_validator_missing_fail_closed`); фабрика без budgets.json → OK/молчание (`test_factory_flow_check_ok_and_silent`, живой прогон `python3 scripts/flow_check.py .` = OK).

**prober (FR-5, D5):** http 200/500, tcp открыт/закрыт, run_cycle запись+ротация 90д, неудачная проба — данные (exit 0), exit 2 без записей на битом JSON/чужой схеме/окне <1, report uptime 99.00<99.9 → exit 1, в бюджете → exit 0, consecutive_failures=3 → НАРУШЕНИЕ независимо от окна, нет данных → exit 0, не-probe tier не вердилятся, линейная интерполяция перцентилей — все покрыты test_sla_prober.py.

**factory_init (FR-4, D3, M-4):** `--help` показывает `--with-sla` (проверено прогоном); без флага SLA-файлы не ставятся (`test_without_flag_no_sla_files`); сценарии `--with-sla` (шаблон==файл, post-init гейт красен, re-run --force сохраняет числа Заказчика и обновляет скрипты) — закодированы с `skipif` до появления шаблона 1.2.

**Машинные ворота ревью:** docstring'и тестов без TC-ID — корректно (раскладка J66: tests/unit — dev); `time.sleep` в диффе отсутствует; секретов/инъекций нет (subprocess с argv-списками, без shell=True); чужие тесты не правились (дифф tests/ — только добавление 4 файлов); маркеры [ops]/[design] — неприменимы (задачи [code][tests]).

**Прогоны (свежие, этот цикл):** SLA-набор `pytest tests/unit/test_sla_*.py -q` → **77 passed, 3 skipped** (3 skipif — шаблон 1.2, ожидаемо); полный `pytest tests/unit -q` → **1582 passed, 3 skipped**; `python3 scripts/flow_check.py .` → **OK**; `pytest tests/unit/test_j65_gates_changelog.py -q` → 5 passed (заявление dev «J65 SLA-коды не ловит» подтверждено исходником: коды собраны в f-строках, TOKEN_RE их не видит).

## Что не проверено

- Шаблон `templates/sla.budgets.template.json` и связанные сценарии factory_init `--with-sla` — файла нет (задача 1.2, вне зоны dev; 3 skipif-теста), проверка при поступлении шаблона.
- `docs/CHANGELOG-gates.md` строка кодов SLA_* — вне зоны dev (эскалация ПМ; красного теста нет — J65 не ловит f-строки).
- Задачи 4.1/4.2/5.1/6.1 (док-волна, factory-map, калибровка на реальных клонах, архивация) — вне диффа стадии impl.
- Прогон `scripts/ci_local.py` — относится к стадии 5.1, не к review-code.

## Эскалация ПМ (не возврат dev)

1. **Задача 1.2:** `templates/**` не в зонах dev (agents/roles.json) — zone-guard BLOCK корректен; шаблон ставит ПМ или пере-делегация с зоной templates. После появления файла снять 3 skipif-теста и вернуть на ревью вместе с фикс-циклом замечания №1.
2. **Задача 2.1 (критерий «Коды — в docs/CHANGELOG-gates.md»):** `docs/**` вне зоны dev — строка кодов SLA_BUDGETS_INVALID/SLA_SECTION_MISSING/SLA_REVIEW_MISSING ставит ПМ; без нее критерий задачи формально не закрыт (это дефект делегации, не dev).
3. Задача 6.1 (arch-review стадия) потребует строки `SLA:` в архитектурном ревью — при обработке эскалаций 1–2 не забыть.

## Возврат

Замечание №1 (major) — доработка тем же dev: фикс `_validate_budget` (+ защита ветки `_validate_target`), две негативные фикстуры, повторный прогон SLA-набора и flow_check; затем ревью review-impl-002 (NNN+1, append-only). Minor №2–4 можно закрыть в том же цикле или согласовать с ПМ как осознанные.
Reviewer-Delegation: deleg-1ef41625b38945e8
