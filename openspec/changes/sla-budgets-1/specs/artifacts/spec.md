# Artifacts Delta: sla-budgets-1

## ADDED Requirements

### Requirement: SLA-бюджеты проекта как машинный артефакт (FR-1, FR-3)

Проект, ведущий SLA-бюджеты, MUST описывать их в `ops/sla/budgets.json` по схеме
`sla-budgets/1`: сервисы с `id`, непустым `budgets`, опциональными `probe`,
`alerts`; бюджет = `metric` + `target` + `tier`; ID — `<service_id>/<metric>`,
метрика уникальна в сервисе. Каждый бюджет MUST нести явно заданный числовой
`target`; незаполненный target и неизвестные ключи/метрики/tier MUST отклоняться.
Числа SLA MUST NOT появляться в фабрике — только в проектах от Заказчика через БА.

#### Scenario: Валидный budgets.json распознан
- **GIVEN** `ops/sla/budgets.json` содержит схему `sla-budgets/1` и сервис `api` с
  бюджетами `availability` (percent+window_days) и `latency_p99_ms` (ms), все target заданы
- **WHEN** валидатор схемы выполняет проверку
- **THEN** список проблем пуст, ID бюджетов — `api/availability` и `api/latency_p99_ms`

#### Scenario: Бюджет без target отклонен
- **GIVEN** в budgets.json у бюджета метрики `throughput` поле `target` равно null
- **WHEN** валидатор схемы выполняет проверку
- **THEN** файл невалиден с проблемой «target не задан» (никаких дефолтных чисел)

#### Scenario: Дубликат метрики в сервисе отклонен
- **GIVEN** сервис `api` содержит два бюджета с метрикой `latency_p95_ms`
- **WHEN** валидатор схемы выполняет проверку
- **THEN** файл невалиден с проблемой «дубликат метрики» (ID бюджета перестал бы быть
  детерминированным)

### Requirement: Модель доказательных уровней бюджета (FR-2)

Каждый бюджет MUST нести validation tier: `probe` | `ci-smoke` | `drill` |
`loadtest` | `declared` — маркировку того, чем доказывается число. Матрица:
`availability` — только `probe`; `backup_rpo_h` — только `drill`;
`latency_p95_ms`/`latency_p99_ms` — `probe`/`ci-smoke`/`loadtest`; вне матрицы —
отклонение. tier `loadtest` MUST подкрепляться файлом-сценарием НТ в `tests/`
проекта; прочие метрики матрицей не ограничены.

#### Scenario: availability с недоказуемым tier отклонена
- **GIVEN** бюджет метрики `availability` несет tier `declared`
- **WHEN** валидатор схемы выполняет проверку
- **THEN** файл невалиден: availability — только probe

#### Scenario: RPO с drill валиден
- **GIVEN** бюджет метрики `backup_rpo_h` несет tier `drill` и target в часах
- **WHEN** валидатор схемы выполняет проверку
- **THEN** файл валиден

#### Scenario: Сценарий НТ отсутствует при tier loadtest
- **GIVEN** бюджет несет tier `loadtest`, а в `tests/` репозитория нет ни одного файла
  с `loadtest` в имени
- **WHEN** структурная проверка проекта выполняется
- **THEN** фиксируется несоответствие: заявленный уровень доказательства не подкреплен

### Requirement: Шаблон SLA-бюджетов и установка каркаса (FR-4)

`templates/sla.budgets.template.json` MUST отражать схему `sla-budgets/1` с
незаполненными target (null) — в фабрике чисел SLA нет ни в каком виде. `factory_init
--with-sla` MUST копировать шаблон в `<target>/ops/sla/budgets.json` и устанавливать
валидатор и prober в проект; без флага SLA-файлы MUST NOT ставиться. Незаполненный
шаблон MUST NOT проходить валидацию: гейты проекта красны, пока числа не заведены
Заказчиком, либо файл удален.

#### Scenario: Установка каркаса по --with-sla
- **GIVEN** factory_init запущен с `--with-sla` на целевой проект
- **WHEN** установка завершается
- **THEN** `<target>/ops/sla/budgets.json` равен шаблону, `sla_budgets.py` и
  `sla_prober.py` присутствуют в `scripts/` проекта

#### Scenario: Незаполненный шаблон не проходит валидацию
- **GIVEN** budgets.json равен шаблону (target = null)
- **WHEN** валидатор схемы выполняет проверку
- **THEN** файл невалиден с проблемами «target не задан» — SLA-гейты не пропускают
  пакеты, пока числа не заведены

#### Scenario: Без --with-sla SLA-файлы не ставятся
- **GIVEN** factory_init запущен без `--with-sla`
- **WHEN** установка завершается
- **THEN** в целевом проекте нет `ops/sla/budgets.json`, `sla_budgets.py`,
  `sla_prober.py`
