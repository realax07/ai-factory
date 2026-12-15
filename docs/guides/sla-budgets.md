# SLA-бюджеты проекта: как завести числа и чем они держатся

Артефакт `ops/sla/budgets.json` — машинный источник SLA-бюджетов проекта.
Фабрика поставляет схему и инструменты; **числа в фабрике не существуют** —
они приходят только от Заказчика через БА (requirements.md, NFR-N) и
фиксируются в budgets.json (согласованность — обязанность БА-этапа).

## 1. Заведение чисел

1. БА спрашивает Заказчика SLA-блок: доступность (%), латентность p95/p99
   ключевых операций, RPO/RTO, нагрузка (rps/объемы). Ответы — дословно в
   `docs/ba/answers_roundN.md`, формулировки — NFR-N в requirements.md.
2. СА/ПМ заполняют `ops/sla/budgets.json` по шаблону
   `templates/sla.budgets.template.json` (schema `sla-budgets/1`):
   каждый бюджет = `{metric, target, tier}` — **без target схема невалидна**.
3. Изменение SLA после релиза = PR на budgets.json (данные, не проза);
   если дизайн конфликтуал с бюджетом — явный статус `конфликт` в `## SLA`
   design.md, пересмотр через тот же PR.

## 2. Модель доказательных уровней (validation tier)

| tier | Что означает | Кто держит |
|---|---|---|
| `probe` | измеряется прод-пробером постоянно | sla_prober (только availability/latency_p95/p99) |
| `ci-smoke` | проверка на стенде в CI с запасом ×2 | CI-гейт проекта |
| `drill` | периодическая ops-процедура (restore) | RUNBOOK/devops |
| `loadtest` | сценарий НТ в тестах проекта (файл tests/**) | явный выбор проекта; гейт SLA_BUDGETS_INVALID проверяет наличие файла |
| `declared` | только декларация | честная фиксация без валидации |

Матрица честности (гейт SLA_BUDGETS_INVALID): `probe` допустим ТОЛЬКО
availability/latency_p95/p99; `rpo` — только `drill`. Иначе — FLOW-ERROR.

## 3. Чем держатся (механика)

- **Проектирование**: гейт SLA_SECTION_MISSING — пересечение «сервисы
  impact.md × сервисы budgets.json» непусто → design.md обязан нести блок
  `## SLA` с трассировкой бюджетов (ID + статус соблюдается/конфликт/не применим).
- **Ревью**: SLA_REVIEW_MISSING — архитектурный review-файл последней итерации
  несет строку `SLA: проверено|конфликт — <решение>|n/a`.
- **Рантайм**: `python3 scripts/sla_prober.py run` — один цикл проб (cron 5 мин);
  `sla_prober.py report` — uptime/перцентили за окно, exit 1 при нарушении
  бюджета или consecutive_failures (для алертов). Хранилище — rolling 90 дней.
- **Регресс**: `flowctl regress --change <id> --final` — часть контракта merge.

## 4. Флоу файла

- Создание: `factory_init --with-sla` (каркас; budgets.json **не перезаписывается**
  при `--force` — числа Заказчика данные проекта, не каркас).
- Нет budgets.json — все SLA-ворота no-op (проект без SLA легален).
- Валидация: `python3 scripts/sla_budgets.py validate ops/sla/budgets.json`.
