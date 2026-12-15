# Deterministic-flow Delta: sla-budgets-1

## ADDED Requirements

### Requirement: Ворота SLA_BUDGETS_INVALID (FR-6, FR-9)

flow_check при наличии `ops/sla/budgets.json` MUST проверять его валидатором
схемы `sla-budgets/1`; любое несоответствие (битый JSON, чужая schema, нарушение
матрицы tier, незаполненный target, дубликаты метрик, бюджет tier `loadtest` без
файла НТ в `tests/`) MUST давать FLOW-ERROR `SLA_BUDGETS_INVALID` с перечнем
проблем. Fallback I3 приоритетнее: нет файла или `services` пуст — no-op всех
SLA-проверок (в т.ч. при чужой schema); неразбираемый JSON fallback не
активирует — FLOW-ERROR.

#### Scenario: Битый tier в budgets.json
- **GIVEN** budgets.json существует, у бюджета tier `measurement` вне перечня пяти
- **WHEN** flow_check выполняется на репозитории
- **THEN** фиксируется FLOW-ERROR SLA_BUDGETS_INVALID с текстом проблемы

#### Scenario: budgets.json отсутствует
- **GIVEN** в репозитории нет `ops/sla/budgets.json`
- **WHEN** flow_check выполняется на репозитории
- **THEN** все SLA-проверки молчат, ошибки нет (проект вправе не вести SLA)

#### Scenario: Пустой budgets.json
- **GIVEN** budgets.json существует, `services` — пустой массив
- **WHEN** flow_check выполняется на репозитории
- **THEN** все SLA-проверки молчат, ошибки нет

#### Scenario: Чужая schema при пустом services — молчание
- **GIVEN** budgets.json существует, ключ `services` отсутствует или пуст, при
  этом `schema` — чужая (не `sla-budgets/1`)
- **WHEN** flow_check выполняется на репозитории
- **THEN** все SLA-проверки молчат, ошибки нет (fallback I3 приоритетнее
  валидации схемы)

#### Scenario: Чужая schema при непустом services — FLOW-ERROR
- **GIVEN** budgets.json существует, `schema` — чужая (`other/9`), при этом
  `services` непустой (сервис `api` со схемно-валидным бюджетом — триггер
  только чужая schema)
- **WHEN** flow_check выполняется на репозитории
- **THEN** фиксируется FLOW-ERROR `SLA_BUDGETS_INVALID` с проблемой вида
  «schema 'other/9' — ожидалась 'sla-budgets/1'»: непустой `services` отключает
  fallback I3, валидация схемы выполняется и отвергает чужую schema

#### Scenario: Неразбираемый JSON — FLOW-ERROR, fallback не активирует
- **GIVEN** budgets.json существует, но не разбирается как JSON (синтаксическая
  ошибка, обрезанный файл)
- **WHEN** flow_check выполняется на репозитории
- **THEN** фиксируется FLOW-ERROR `SLA_BUDGETS_INVALID` с причиной разбора:
  неразбираемый JSON fallback I3 не активирует — отсутствие сервисов установить
  нельзя, молчаливый PASS запрещен (fail-closed, NFR-5)

### Requirement: Ворота SLA_SECTION_MISSING (FR-7)

Если в impact.md активного пакета упоминается сервис из budgets.json, design.md
пакета MUST содержать блок `## SLA` с трассировкой каждого бюджета затронутых
сервисов: `- <service_id>/<metric> — соблюдается | конфликт | не применим`.
Отсутствие блока, ID или статуса MUST давать FLOW-ERROR `SLA_SECTION_MISSING`.
Статус «конфликт» MUST сопровождаться правкой budgets.json в диффе пакета; конфликт
без правки или неопределимый дифф — FLOW-ERROR (fail-closed). Нет пересечения —
проверка no-op.

#### Scenario: Затронутый сервис без блока SLA
- **GIVEN** budgets.json описывает сервис `api`, impact.md активного пакета упоминает
  `api`, в design.md пакета блока `## SLA` нет
- **WHEN** flow_check выполняется на репозитории
- **THEN** фиксируется FLOW-ERROR SLA_SECTION_MISSING: SLA-затрагивающий пакет без
  блока SLA не проходит ворота

#### Scenario: Блок SLA без ID затронутых бюджетов
- **GIVEN** блок `## SLA` в design.md есть, но бюджет `api/latency_p99_ms` затронутого
  сервиса в нем не трассирован
- **WHEN** flow_check выполняется на репозитории
- **THEN** фиксируется FLOW-ERROR SLA_SECTION_MISSING: нет ID затронутого бюджета

#### Scenario: Конфликт без правки budgets.json
- **GIVEN** в блоке `## SLA` бюджет помечен «конфликт», дифф пакета не трогает
  `ops/sla/budgets.json`
- **WHEN** flow_check выполняется на репозитории
- **THEN** фиксируется FLOW-ERROR SLA_SECTION_MISSING: пересмотр SLA обязан изменить
  машинный артефакт

#### Scenario: Конфликт с правкой budgets.json проходит
- **GIVEN** бюджет помечен «конфликт — пересмотр SLA: 500→300ms», дифф пакета содержит
  изменение `ops/sla/budgets.json`
- **WHEN** flow_check выполняется на репозитории
- **THEN** ошибки нет, пакет проходит ворота

#### Scenario: База сравнения недоступна — fail-closed FLOW-ERROR
- **GIVEN** в блоке `## SLA` бюджет помечен «конфликт», а базу сравнения диффа
  определить нельзя: git недоступен или `git merge-base HEAD origin/main` не
  определил базу (например, нет origin/main)
- **WHEN** flow_check выполняется на репозитории
- **THEN** фиксируется FLOW-ERROR `SLA_SECTION_MISSING` с честной причиной
  («дифф не проверяем: …»): неопределимое состояние не проходит молчаливым
  PASS (fail-closed, NFR-5)

#### Scenario: Нет пересечения сервисов
- **GIVEN** impact.md пакета не упоминает ни один id сервисов budgets.json
- **WHEN** flow_check выполняется на репозитории
- **THEN** проверка no-op, ошибки нет

### Requirement: Ворота SLA_REVIEW_MISSING (FR-8)

Пакет в SLA-условии (в impact.md есть сервис из budgets.json) с существующим
architecture-ревью `test-model/reviews/<change-id>/review-NNN-architecture.md` MUST
иметь в актуальной итерации (максимальный NNN) строку `SLA:` со значением
`проверено` | `конфликт — <решение>` | `n/a`; отсутствие строки MUST давать
FLOW-ERROR `SLA_REVIEW_MISSING`. Ревью отсутствует вовсе — проверка no-op: порядок
этапов держат стадии пакета и вердикт-ворота архитектора.

#### Scenario: Ревью без строки SLA
- **GIVEN** пакет в SLA-условии, test-model/reviews/<change>/review-001-architecture.md
  существует и не содержит строки `SLA:`
- **WHEN** flow_check выполняется на репозитории
- **THEN** фиксируется FLOW-ERROR SLA_REVIEW_MISSING

#### Scenario: Ревью со строкой SLA проходит
- **GIVEN** актуальное architecture-ревью содержит `SLA: проверено`
- **WHEN** flow_check выполняется на репозитории
- **THEN** ошибки нет

#### Scenario: Ревью отсутствует
- **GIVEN** пакет в SLA-условии, каталог test-model/reviews/<change>/ пуст
- **WHEN** flow_check выполняется на репозитории
- **THEN** SLA_REVIEW_MISSING не срабатывает (порядок этапов держат ворота архитектора)

#### Scenario: Поздний return отменяет старую строку SLA
- **GIVEN** review-001 содержит `SLA: проверено`, review-002 (актуальная итерация) —
  без строки `SLA:`
- **WHEN** flow_check выполняется на репозитории
- **THEN** фиксируется FLOW-ERROR SLA_REVIEW_MISSING по review-002
