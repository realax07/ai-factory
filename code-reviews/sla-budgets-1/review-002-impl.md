# Code review — sla-budgets-1 / стадия impl, цикл 2 (повторное ревью по review-impl-001 «Вернуть»)

Commit: 7d52c9e28f064de6e0402720016ddb462cba28d5

- **Проверяемый коммит:** 7d52c9e28f064de6e0402720016ddb462cba28d5 (HEAD worktree pipeline-sla-budgets-1-90a9d05a, дифф 340eb29..7d52c9e — цикл доработки поверх 231c224~1..340eb29, проверенного в review-impl-001)
- **Ревьюер:** pi:code-reviewer (review-code, Флоу 4)
- **Арбитры:** openspec/changes/sla-budgets-1/{design.md (D1–D9), requirements.md r1, specs/{artifacts,deterministic-flow}/spec.md}, PLAN-sla-budgets-1.md
- **Дифф цикла:** scripts/{sla_budgets.py +22−8, sla_prober.py +43−20, flow_check.py +15−8}, tests/unit/test_sla_{budgets_schema(+25),gates(+55−4),prober(+50)}.py, tasks.md +23 (append-only примечания цикла 2), feature/sla-budgets-1/{README.md, sla.budgets.template.draft.json} (новые, зона dev `feature/*` по agents/roles.json — передача ПМу файлом)

## Вердикт: Одобрить

Все четыре замечания review-impl-001 закрыты адресно и с негативными фикстурами. Major #1: нестроковая/unhashable метрика — проблема в списке, не TypeError — подтверждено живым прогоном валидатора (rc=1, `метрика {'a': 1} — не строка (FR-1)`) и гейта (стандартная строка `FLOW-ERROR: SLA_BUDGETS_INVALID: …`, stderr пуст, traceback отсутствует); prober на той же фикстуре — exit 2 до старта проб, хранилище не создается. Minor #2–4 исправлены строго в формулировках арбитров: design D6 «регистронезависимый ключ» (значение case-sensitive), спека deterministic-flow «файл с `loadtest` в имени» (basename), семантика «латентность неуспешной — время до ошибки» зафиксирована в докстрингах prober. Регресс зеленый на свежих прогонах этого цикла. Открытые пункты — только эскалации ПМ, вне зоны dev (см. ниже), impl-стадия в части задач 1.1/1.3/2.1/3.1 готова к приемке.

## Закрытие замечаний review-impl-001

| # | Уровень | Статус | Факт проверки (этот цикл) |
|---|---------|--------|---------------------------|
| 1 | major | **Закрыт** | `scripts/sla_budgets.py:_validate_budget`: `metric_is_str = isinstance(metric, str)`; при нестроковой — проблема «не строка (FR-1)»; все использования `metric` как ключа (`METRIC_TIERS`, `METRIC_TARGET_KEYS`) под guard'ом; `tier not in TIERS` безопасен (кортеж, сравнение); `_validate_target` достижима только при строковой метрике из перечня и сама проверяет `isinstance(target, dict)`. Живо: валидатор rc=1 с проблемой (не crash), гейт — FLOW-ERROR без traceback, prober run — exit 2, `not store.exists()`. Фикстуры: `test_non_string_metric_is_problem_not_crash` (dict/list/42), `test_non_string_metric_target_not_checked`, `test_sla_budgets_invalid` + параметр `non_string_metric_budgets`, `test_cli_run_non_string_metric_exit_2_no_writes`. |
| 2 | minor | **Закрыт** | `scripts/flow_check.py:SLA_REVIEW_LINE_RE` — `re.I` убран, регистронезависимость ключа задана явно `[Ss][Ll][Aa]`, значение case-sensitive — соответствует design D6 (строка 109: «регистронезависимый ключ»). Фикстуры: `test_review_key_case_insensitive` (`sLa: проверено` → PASS), `test_review_value_case_sensitive` (`SLA: ПРОВЕРЕНО` → SLA_REVIEW_MISSING). |
| 3 | minor | **Закрыт** | `sla_loadtest_problems`: поиск сужен к `p.name.lower()` (basename) вместо пути; текст проблемы синхронно «в имени файла». Соответствует спеке deterministic-flow/design D6: «файл `tests/**` с `loadtest` в имени». Фикстуры: `test_loadtest_only_in_dirname_does_not_count` (`tests/loadtest/scenario.py` → SLA_BUDGETS_INVALID), существующий PASS-кейс адаптирован к `loadtest/loadtest_scenario.py` (собственный тест dev, адаптация по смыслу замечания — допустимо). |
| 4 | minor | **Закрыт** | `sla_prober.py report`: p95/p99 — по `ok_latencies` (только ok=1); при нуле успешных — строка «uptime 0.00% — успешных проб нет, латентность не измерена», вердикт латентности не выносится, ложного НАРУШЕНИЯ нет; availability-вердикт по-прежнему по всем пробам окна (корректно); выбор зафиксирован в докстрингах модуля и `report` — гайд 4.1 писать по нему. Фикстуры: `test_report_percentiles_over_successful_only` (p99 успешных=100, таймаут-5000 не завышает), `test_report_zero_successful_latency_verdict_not_issued`. |

## Замечания цикла 2

Блокирующих и major/minor замечаний нет. Вкусовых нет.

## Проверенные Scenario (актуальные для цикла, свежие прогоны в этом же цикле)

- **Major-сценарий спеки (артефакты + deterministic-flow):** нестроковая метрика — валидатор возвращает проблему (living-прогон `sla_budgets.py` на unhashable-фикстуре: rc=1, одна проблема, stderr пуст); гейт сохраняет MUST-формат `FLOW-ERROR SLA_BUDGETS_INVALID` с перечнем проблем (living-прогон `flow_check.py` на fixture-репо: строка `FLOW-ERROR: SLA_BUDGETS_INVALID: ops/sla/budgets.json — … не строка (FR-1)`, Traceback в stderr отсутствует); prober `run` — exit 2 без старта проб и без создания хранилища (`test_cli_run_non_string_metric_exit_2_no_writes`; спека artifacts: «Невалидный budgets.json — exit 2 без старта проб»).
- **Регресс цикла 1 сохранен:** SLA-набор `pytest tests/unit/test_sla_*.py -q` → **88 passed, 3 skipped** (3 skipif — шаблон 1.2, ожидаемо); полный `pytest tests/unit -q` → **1593 passed, 3 skipped** (было 1582: +11 новых тестов цикла 2, падений нет); `python3 scripts/flow_check.py .` → **OK**; `openspec validate --all --strict` → **6 passed**.
- **Верификация черновика шаблона (передача ПМу, задача 1.2):** живой прогон `python3 scripts/sla_budgets.py feature/sla-budgets-1/sla.budgets.template.draft.json` → rc=1, **ровно 3 проблемы**, все «target не задан — никаких дефолтных чисел (FR-3)», иных нет; матрица D2 соблюдена (availability/probe, latency_p99_ms/probe, backup_rpo_h/drill — M-3 не нарушен); strict-ключи чистые; чисел SLA нет (target=null везде). Заявление README файла подтверждено прогоном. Путь передачи — зона dev (`feature/*` в agents/roles.json), обхода zone-guard нет: templates/** не создавался.
- **Машинные ворота ревью:** docstring'и unit-тестов без TC-ID — корректно (раскладка J66, помечено в шапках тест-файлов); `time.sleep(` в диффе нет; секретов/инъекций нет (скан `shell=True|eval|exec|os.system|pickle` — чисто; subprocess у flow_check — argv-списки); чужие тесты не правились (дифф tests/ — только 3 SLA-файла, все авторства dev этого change); маркеры [ops]/[design] — неприменимы.
- **Append-only дисциплина:** tasks.md — только добавленные примечания цикла 2 поверх примечаний цикла 1; чекбоксы 1.1–3.1 не отмечены сознательно (объяснено: гейт J10 vs порядок flow-gate-2 → review-code в манифесте) — отметить после approve.

## Что не проверено

- `templates/sla.budgets.template.json` и снятие 3 skipif-тестов (задача 1.2) — файла еще нет; проверка при размещении ПМом (черновик верифицирован, см. выше).
- Строка кодов SLA_* в `docs/CHANGELOG-gates.md` (критерий задачи 2.1) — вне зоны dev, не размещена.
- Задачи 4.1/4.2/5.1/6.1 (док-волна, factory-map, калибровка, arch-review/архивация) — вне диффа стадии impl.
- Полное поведение report при availability-бюджете и нуле успешных проб — ветка не изменялась (unchanged от цикла 1), отдельно не воспроизводилась; покрытие есть в тестах цикла 1 (uptime 99.00 → exit 1).

## Эскалация ПМ (не возврат dev, без изменения вердикта)

1. **Задача 1.2:** разместить `templates/sla.budgets.template.json` из `feature/sla-budgets-1/sla.budgets.template.draft.json` (инструкция в feature/sla-budgets-1/README.md; копировать дословно — валидатор на черновике уже верифицирован). 3 skipif-теста снимутся автоматически.
2. **Задача 2.1:** строка кодов SLA_BUDGETS_INVALID/SLA_SECTION_MISSING/SLA_REVIEW_MISSING в `docs/CHANGELOG-gates.md` — постановка ПМом закрывает критерий задачи.
3. **Задача 6.1:** arch-review обязан нести строку `SLA: проверено|конфликт — <решение>|n/a` (dogfood R6) — учесть при диспатче архитектора.
Reviewer-Delegation: deleg-ed045676a95c40b6
