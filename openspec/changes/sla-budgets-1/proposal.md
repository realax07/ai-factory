# Proposal: sla-budgets-1 (SLA-бюджеты как машинный артефакт конвейера)

## Why

SLA сервиса (доступность, латентность p95/p99, RPO/RTO) сегодня существует только
как проза в NFR проектов и не имеет машинного представления: нельзя механически
проверить, что (а) SLA учтен в проектировании change-пакета, (б) пакет отревьюирован
архитектором на предмет SLA, (в) уровень доказательности бюджета честно маркирован.
Заказчик (решения 2026-12-08, дословно — PLAN-sla-budgets.md): «Подумай только
хорошенько, какие SLA заложить и как их держать. Возможно это не .md а что то более
статичное»; «Мы фабрику тюним. Там разные проекты могут быть и разные SLA. Не надо
завязываться на текущие проекты».

Источник требований: `requirements.md` пакета (дистиллят PLAN-sla-budgets.md).

## What Changes

- Новый машинный артефакт проекта: `ops/sla/budgets.json` (схема `sla-budgets/1`) —
  сервисы с probe, бюджетами (metric + явный target + validation tier) и alerts.
  Никаких дефолтных чисел: без явного target валидатор отклоняет файл; числа живут
  только в проектах и приходят от Заказчика через БА.
- Модель доказательных уровней (validation tier) на каждом бюджете:
  `probe | ci-smoke | drill | loadtest | declared`; схема отсекает несоответствия
  (availability — только probe; RPO — только drill; латентность — probe/ci-smoke/loadtest;
  симметрично tier=probe — только availability/латентность: probe не измеряет прочее).
- `scripts/sla_budgets.py` — общий stdlib-валидатор схемы; `scripts/sla_prober.py` —
  generic prober (stdlib): HTTP/TCP пробы → rolling-хранилище (SQLite, 90 дней) →
  подкоманды `run` (цикл проб для cron) и `report` (uptime/перцентили за окно,
  exit 1 при нарушении бюджета — для алертов).
- Три структурных ворота в `flow_check.py` (в стиле существующих правил):
  `SLA_BUDGETS_INVALID` (валидатор + проверка файла НТ при tier `loadtest`),
  `SLA_SECTION_MISSING` (блок `## SLA` в design.md пакета,
  трассировка ID + статус, конфликт обязан править budgets.json), `SLA_REVIEW_MISSING`
  (строка `SLA:` в architecture-ревью пакета). Пустой/отсутствующий budgets.json →
  все SLA-ворота no-op (fallback-правило I3, приоритет над валидацией).
- `factory_init`: шаг установки каркаса `--with-sla` (шаблон → `ops/sla/budgets.json`,
  prober + валидатор в COPY_FILES; существующий budgets.json не перезаписывается
  даже при `--force` — числа Заказчика, не каркас); шаблон
  `templates/sla.budgets.template.json` —
  без чисел (незаполненные target), числа заводит проект.
- Док-волна: `docs/guides/sla-budgets.md` (заведение чисел, tier-модель, prober/cron),
  строки в таблицы README фабрики.

## Scope

**In scope:** схема, шаблон, валидатор, prober, три гейта flow_check, factory_init,
документация, негативные фикстуры (unit-тесты).

**Out of scope:** нагрузочный генератор (tier `loadtest` требует наличия сценария НТ
в тестах проекта, фабрика его не поставляет); отправка алертов в каналы (prober
возвращает exit-код, маршрутизацию делает cron проекта); контентные эвристики
«хороший ли SLA-блок» (только структурные проверки); заведение чисел SLA для
существующих проектов (отдельное решение Заказчика на сторону БА проекта).

## Approach

Brownfield-адресно: движок ворот не переписывается — три правила в `flow_check.py`
по образцу существующих структурных проверок; валидатор схемы — общий модуль,
который импортируют и flow_check, и prober (одна трактовка схемы, D4 design.md).
Отклонение от плана (путь architecture-ревью: канон `test-model/reviews/<id>/…`
вместо `code-reviews/<id>/…`) зафиксировано в design.md D8 как «интерпретация СА»
и вынесено на подтверждение ПМ — план-путь недостижим для роли `pi:architect`
(зона архитектора и вердикт-ворота J46).

## Impact

- Specs: `artifacts` (4 ADDED), `deterministic-flow` (3 ADDED).
- Code: +`scripts/sla_budgets.py`, +`scripts/sla_prober.py`; `scripts/flow_check.py`
  (три правила), `scripts/factory_init.py` (COPY_FILES + `--with-sla`).
- Docs/templates: +`templates/sla.budgets.template.json`, +`docs/guides/sla-budgets.md`,
  `docs/CHANGELOG-gates.md`, README.md.
- Совместимость: проекты без `ops/sla/budgets.json` не затронуты (гейты no-op).
