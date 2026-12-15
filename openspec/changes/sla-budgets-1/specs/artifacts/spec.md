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

Каждый бюджет MUST нести validation tier: `probe` | `ci-smoke` | `drill` | `loadtest` |
`declared`. Матрица: `availability` — только `probe`; `backup_rpo_h` — только `drill`;
`latency_p95_ms`/`latency_p99_ms` — `probe`/`ci-smoke`/`loadtest`; tier `probe` —
только availability/latency; прочие метрики — любой tier, кроме `probe`. Вне матрицы —
отклонение. tier `loadtest` MUST подкрепляться файлом-сценарием НТ в `tests/` —
проверяет гейт `SLA_BUDGETS_INVALID` (валидатор — data-level).

#### Scenario: availability с недоказуемым tier отклонена
- **GIVEN** бюджет метрики `availability` несет tier `declared`
- **WHEN** валидатор схемы выполняет проверку
- **THEN** файл невалиден: availability — только probe

#### Scenario: RPO с drill валиден
- **GIVEN** бюджет метрики `backup_rpo_h` несет tier `drill` и target в часах
- **WHEN** валидатор схемы выполняет проверку
- **THEN** файл валиден

#### Scenario: RPO с tier вне drill отклонен
- **GIVEN** бюджет метрики `backup_rpo_h` несет tier вне матрицы (например,
  `declared`) и target в часах
- **WHEN** валидатор схемы выполняет проверку
- **THEN** файл невалиден с проблемой вида «метрика backup_rpo_h не сочетается
  с tier declared (матрица design D2: допустимо drill)» — RPO доказуем только
  разбором восстановительного drill

#### Scenario: tier probe на неизмеряемой пробой метрике отклонен
- **GIVEN** бюджет метрики `throughput` несет tier `probe`
- **WHEN** валидатор схемы выполняет проверку
- **THEN** файл невалиден: tier `probe` допустим только availability/latency —
  http/tcp-проба не измеряет throughput, бюджет остался бы навсегда без
  доказательства

#### Scenario: Сценарий НТ отсутствует при tier loadtest
- **GIVEN** budgets.json валиден по схеме, но бюджет несет tier `loadtest`, а в
  `tests/` репозитория нет ни одного файла с `loadtest` в имени
- **WHEN** flow_check выполняется на репозитории (гейт `SLA_BUDGETS_INVALID`)
- **THEN** фиксируется FLOW-ERROR `SLA_BUDGETS_INVALID`: заявленный уровень
  доказательства не подкреплен файлом-сценарием НТ

### Requirement: Шаблон SLA-бюджетов и установка каркаса (FR-4)

`templates/sla.budgets.template.json` MUST отражать схему `sla-budgets/1` с target =
null. `factory_init --with-sla` MUST копировать шаблон в
`<target>/ops/sla/budgets.json` и ставить валидатор и prober; без флага SLA-файлы
не ставятся. Повторный прогон (вкл. `--force`) MUST NOT перезаписывать budgets.json:
файл есть → skip, скрипты обновляются. Шаг factory.lock (J65.7) MUST NOT проваливать
установку при недоступной git-точке (WARNING). Незаполненный шаблон валидацию не
проходит.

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

#### Scenario: Повторный прогон не затирает числа Заказчика
- **GIVEN** в целевом проекте `ops/sla/budgets.json` уже заполнен числами от
  Заказчика, factory_init запущен повторно с `--with-sla --force`
- **WHEN** установка завершается
- **THEN** `ops/sla/budgets.json` не изменяется (числа Заказчика на месте), шаг
  установки шаблона пропущен с предупреждением, `sla_budgets.py` и `sla_prober.py`
  в `scripts/` проекта обновлены

#### Scenario: Без --with-sla SLA-файлы не ставятся
- **GIVEN** factory_init запущен без `--with-sla`
- **WHEN** установка завершается
- **THEN** в целевом проекте нет `ops/sla/budgets.json`, `sla_budgets.py`,
  `sla_prober.py`

#### Scenario: Нет git-точки фабрики — lock не записан, установка не проваливается
- **GIVEN** factory_init запущен с `--with-sla` из клона фабрики, где git-точку
  для lock определить нельзя (нет HEAD, нет ссылки main или HEAD не влит в main)
- **WHEN** установка завершается
- **THEN** каркас SLA установлен (`<target>/ops/sla/budgets.json` равен шаблону,
  `sla_budgets.py` и `sla_prober.py` в `scripts/` проекта), `factory.lock` не
  записан, в stdout строка вида `FACTORY-INIT WARNING: factory.lock не записан:
  …`; установка не провалена шагом lock

### Requirement: Prober: сбор проб и отчетность (FR-5)

`scripts/sla_prober.py` MUST предоставлять `run` (цикл HTTP/TCP проб сервисов
с probe, запись каждой пробы в rolling-хранилище, ротация записей старше 90
дней; неудачная проба — данные, не ошибка: exit 0) и `report` (uptime за окно
и перцентили латентности p95/p99; вердикты только бюджетам tier `probe` метрик
`availability`/`latency_p95_ms`/`latency_p99_ms`, прочие tier не оценивает;
нарушение бюджета или `consecutive_failures` — exit 1).
Невалидный budgets.json — exit 2 без старта проб.

#### Scenario: run пишет пробы и ротирует хранилище
- **GIVEN** budgets.json содержит сервис с http-probe, в хранилище есть записи
  старше 90 дней
- **WHEN** `sla_prober.py run` выполняется
- **THEN** результат пробы (ok, latency_ms) дописан в хранилище, записи старше
  90 дней удалены, exit 0 — в том числе при неуспешной пробе

#### Scenario: report сигналит при нарушении бюджета
- **GIVEN** хранилище содержит пробы за окно; бюджет `api/availability` (tier
  `probe`) нарушен (uptime ниже target) либо последние N проб подряд неуспешны
  (`consecutive_failures` из alerts)
- **WHEN** `sla_prober.py report` выполняется
- **THEN** печатает uptime % и p95/p99 latency по сервисам, exit 1; бюджетов
  прочих tier в вердиктах нет

#### Scenario: Невалидный budgets.json — exit 2 без проб
- **GIVEN** `ops/sla/budgets.json` не проходит валидацию схемы
- **WHEN** `sla_prober.py run` выполняется
- **THEN** exit 2, пробы не стартуют, новых записей в хранилище нет
