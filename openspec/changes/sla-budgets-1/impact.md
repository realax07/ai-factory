# Impact-карта — sla-budgets-1

> Заполнена при create_change (J58, шаблон templates/impact.template.md) до dev-задач.
> Reviewers сверяют карту с диффом PR; pr_validate сверяет дифф с scripts/impact_rules.json.

## Затронутые сервисы

Фабрика-конвейер (этот репозиторий), адресно:

- `scripts/flow_check.py` — три новых структурных правила SLA_* (добавление, без
  изменения существующих кодов/правил);
- `scripts/sla_budgets.py` — НОВЫЙ (stdlib-валидатор схемы sla-budgets/1);
- `scripts/sla_prober.py` — НОВЫЙ (CLI run/report, SQLite-хранилище);
- `scripts/factory_init.py` — шаг `--with-sla`, пополнение COPY_FILES;
- `templates/sla.budgets.template.json` — НОВЫЙ;
- `docs/guides/sla-budgets.md`, `docs/CHANGELOG-gates.md`, `README.md` — док-волна;
- `factory-map.html` — актуализация панели «Машина ворот (scripts/)» и счетчика
  скриптов после impl (задача 4.2, ревью m-1).

Проекты на конвейере кодом не затрагиваются: гейты у них no-op до заведения
`ops/sla/budgets.json` (fallback, design D7).

## Контракты

OpenAPI-дельт нет (HTTP API не появляется). `contracts/artifact_contract.md` не
меняется: SLA-гейты — структурные правила flow_check, порядок этапов и контракты
передачи те же. `contracts/flow_control_contract.md` не меняется (flow_transition
не трогается).

## Статика (static_v?)

Не трогается: frontend/static|templates отсутствуют в диффе, static_v не меняется.

## Deploy-матрица и RUNBOOK

Новый сервис не появляется (prober — скрипт проекта, ставится factory_init; сам
фабричный репозиторий prober по крону не гоняет). Порядок выкатки: merge в main →
для желающих вести SLA проектов: `factory_init.py --target <project> --with-sla`
(шаблон → `ops/sla/budgets.json`, prober+валидатор в scripts/) → заведение чисел
Заказчиком через БА → крон `sla_prober.py run`. Откат — revert ветки (миграций нет).
RUNBOOK не дополняется (нет новой единицы деплоя фабрики).

## Миграции

Нет миграций данных. SQLite-хранилище prober создается при первом `run`
(CREATE TABLE IF NOT EXISTS), схема версионирована не требуется (одна таблица,
retention 90 дней).

## Тесты

- Новые unit-тесты (tests/unit, без TC-кейсов — правило 6): `test_sla_budgets_schema.py`
  (схема/матрица/target, fixture tier=probe на throughput — M-3),
  `test_sla_prober.py` (run/report/ротация на локальном сокете и
  инъекции проб), `test_sla_gates.py` (негативные фикстуры плана + loadtest-файл
  и fallback-приоритет на fixture-репо в tmp_path), `test_sla_factory_init.py`
  (--with-sla, fixture повторного прогона без перезаписи чисел — M-4).
- Регресс-домены: полный `pytest tests/unit -q` (654+ тестов — совместимость ворот,
  NFR-4), `python3 scripts/ci_local.py`, flow_check на клонах реальных репо до
  негативных фикстур (калибровка, design D9).
- План прогонов — раздел «План тестовых прогонов» в tasks.md.
