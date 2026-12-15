# SDD — sla-budgets-1 (SLA-бюджеты как машинный артефакт конвейера)

> Системный дизайн change-пакета. Поведение — в дельтах спек
> (openspec/changes/sla-budgets-1/specs/); здесь — как это устроено внутри.
> Требования — requirements.md r1; решения — design.md D1–D9.

## 1. Стек и ограничения

- Python 3.11+ stdlib только (NFR-1): json, sqlite3, socket, urllib.request,
  argparse, pathlib, re, datetime. Тесты — pytest (уже в фабрике).
- Никаких внешних зависимостей, никакого генератора нагрузки, никаких сетевых
  сервисов в составе фабрики.
- Детерминизм (NFR-3): валидатор и гейты — чистые функции от файлов репозитория
  (+ git merge-base/diff для конфликта — единственная внешняя команда, fail-closed).

## 2. Компоненты

| Компонент | Файл | Назначение | Потребители |
|---|---|---|---|
| Валидатор схемы | `scripts/sla_budgets.py` | `load(path) -> Any` (json), `validate(data) -> list[str]` — схема sla-budgets/1 целиком (D1/D2) | flow_check (гейты), sla_prober (pre-run), тесты |
| Prober | `scripts/sla_prober.py` | CLI `run` / `report` (D5), HTTP/TCP пробы, SQLite-хранилище | cron проекта, алерты по exit-коду |
| Гейты | `scripts/flow_check.py` | три правила SLA_* в `check()` (D6/D7) | gate-стадии манифестов, CI |
| Шаблон | `templates/sla.budgets.template.json` | каркас budgets.json, target=null (D3) | factory_init --with-sla |
| Установщик | `scripts/factory_init.py` | шаг `--with-sla`, пополнение COPY_FILES (D3) | bootstrap проектов |

## 3. Контракты

### 3.1 budgets.json (схема sla-budgets/1) —см. design D1

```
root:        {schema: "sla-budgets/1", services: [service]}
service:     {id: slug, budgets: [budget], probe?: probe, alerts?: alerts}
budget:      {metric: enum, target: dict (числовой, по метрике), tier: enum}
probe:       {type: "http"|"tcp", url? (http), host?+port? (tcp), timeout_s: >0}
alerts:      {consecutive_failures: int>0, channel: str}   # оба или ни одного
ID бюджета:  "<service_id>/<metric>"   # метрика уникальна в сервисе
```

Матрица tier (D2): availability→probe; backup_rpo_h→drill; latency_p95_ms,
latency_p99_ms→probe|ci-smoke|loadtest; tier=probe — только availability/latency_*
(M-3); throughput/queue_ready_p95_s/rto_min — любой tier, кроме probe.
target-словари: availability {percent>0,≤100, window_days int>0};
latency_* {ms>0}; throughput {rps>0}; queue_ready_p95_s {seconds>0};
backup_rpo_h {hours>0}; rto_min {minutes>0} (интерпретация СА, ОВ-2).
Граница компонента: валидатор — чисто data-level, файлы репо (tests/**,
loadtest-сценарии) не видит; проверку tier=loadtest выполняет гейт
SLA_BUDGETS_INVALID (§3.4, M-2).

### 3.2 CLI sla_prober.py

```
sla_prober.py run    [--budgets PATH] [--store PATH]
sla_prober.py report [--budgets PATH] [--store PATH] [--window-days N]
```
- дефолты путей: `--budgets ops/sla/budgets.json`, `--store ops/sla/history.db`.
- `run`: валидация → пробы всех сервисов с probe (http GET / tcp connect,
  таймаут из схемы) → INSERT в SQLite → ротация < now−90d → exit 0 (неудачные
  пробы — данные), exit 2 (невалидный budgets.json / внутренняя ошибка).
- `report`: валидация → выборка окна → по сервису: uptime %, p95/p99 latency_ms,
  вердикты бюджетов tier=probe метрик availability/latency; consecutive_failures:
  N последних проб подряд неуспешны → нарушение → exit 1; иначе exit 0; exit 2 —
  ошибка. Бюджеты прочих tier prober не оценивает (их доказывают ci-smoke/drill/
  loadtest — честность tier-модели).
- stdout report — человекочитаемый текст; машинный разбор не требуется (алерты —
  по exit-коду, Won't requirements: отправку в каналы не делаем).

### 3.3 SQLite-хранилище

```
probes(ts INTEGER, service TEXT, ok INTEGER, latency_ms INTEGER)
```
CREATE TABLE IF NOT EXISTS при первом run; retention 90 дней DELETE после записи;
одна таблица — версионирование не нужно (impact.md «Миграции»).

### 3.4 Гейты flow_check (D6/D7)

Проводка в `check()`, секция рядом с существующими структурными правилами; активные
пакеты = `openspec/changes/*` кроме `archive/`, `_*`. Общий контекст: файл budgets
отсутствует или `services` пуст/отсутствует (в разобранном JSON) → no-op всех
SLA-правил; fallback приоритетнее валидации — чужая schema/прочие несоответствия
при пустом services молчат (m-2), неразбираемый JSON fallback не активирует
(FLOW-ERROR).

| Код | Условие | Реакция |
|---|---|---|
| SLA_BUDGETS_INVALID | файл есть, `validate()` вернул проблемы, ИЛИ бюджет tier=`loadtest` без файла `tests/**` с `loadtest` в имени (проверка репо у гейта, M-2) | FLOW-ERROR, до 5 проблем в сообщении |
| SLA_SECTION_MISSING | пересечение impact×budgets ≠ ∅ И (нет блока `## SLA` ИЛИ нет ID/статуса затронутых бюджетов ИЛИ «конфликт» без правки budgets.json в диффе) | FLOW-ERROR с перечнем недостающего |
| SLA_REVIEW_MISSING | SLA-условие И актуальное review-NNN-architecture.md есть И нет `SLA: проверено\|n/a\|конфликт — …` | FLOW-ERROR |

Блок `## SLA` (парсинг): строки `^[-*]\s*<id>\s*[—–:-]\s*(соблюдается|конфликт|
не применим)\b` в секции от заголовка `## SLA` до следующего `##`. Конфликт-дифф:
`git merge-base HEAD origin/main` → `git diff --name-only <base> HEAD --
ops/sla/budgets.json`; git недоступен → FLOW-ERROR (NFR-5). Коды — в
docs/CHANGELOG-gates.md (задача 2.1).

## 4. Интеграции

- flow_check импортирует sla_budgets (одна трактовка схемы; паттерн импорта — как
  factory_paths в flow_check).
- factory_init: `--with-sla` → copy template → `<target>/ops/sla/budgets.json`;
  `scripts/sla_budgets.py`, `scripts/sla_prober.py` → в перечень устанавливаемых
  файлов (COPY_FILES-механика существующая). Без флага — нет. Повторный прогон
  (включая `--force`) не перезаписывает существующий budgets.json: файл есть →
  skip с предупреждением (числа — данные Заказчика, M-4); устанавливаемые скрипты
  обновляются.
- Тесты: tests/unit/test_sla_budgets_schema.py, test_sla_prober.py,
  test_sla_gates.py, test_sla_factory_init.py (unit-раскладка, TC не требуются).

## 5. Точки расширения

- Новая метрика/ограничение матрицы — правка валидатора + шаблона (minor); чужие
  схемы (`schema != sla-budgets/1`) отклоняются, миграция = версия схемы
  `sla-budgets/2` при необходимости.
- Матрица — таблица в коде (data-driven), не if-лес: добавление строки — одно
  изменение данных (прецедент правил flow_transition D3 детерминированного флоу).
- Сторонние proof-уровни (например `drill-external`) — не вводятся; five-tier
  перечень закрыт планом.

## 6. Матрица трассировки

| Источник | Requirement (дельта) | Задача |
|---|---|---|
| FR-1 (артефакт, ID, strict) | artifacts: «SLA-бюджеты проекта как машинный артефакт» | 1.1 |
| FR-2 (tier-матрица, loadtest-файл) | artifacts: «Модель доказательных уровней бюджета» (loadtest-файл — через гейт SLA_BUDGETS_INVALID, M-2) | 1.1, 2.1 |
| FR-3 (без дефолтных чисел) | artifacts: «SLA-бюджеты…» (Scenario «Бюджет без target») | 1.1 |
| FR-4 (шаблон + factory_init, без перезаписи чисел M-4) | artifacts: «Шаблон SLA-бюджетов и установка каркаса» (Scenario повторного прогона) | 1.2, 3.1 |
| FR-5 (prober run/report, ротация 90d, exit 0/1/2) | artifacts: «Prober: сбор проб и отчетность» | 1.3 |
| FR-6 (SLA_BUDGETS_INVALID) | deterministic-flow: «Ворота SLA_BUDGETS_INVALID» | 2.1 |
| FR-7 (SLA_SECTION_MISSING) | deterministic-flow: «Ворота SLA_SECTION_MISSING» | 2.1 |
| FR-8 (SLA_REVIEW_MISSING) | deterministic-flow: «Ворота SLA_REVIEW_MISSING» | 2.1 |
| FR-9 (fallback I3) | deterministic-flow: «Ворота SLA_BUDGETS_INVALID» (Scenarios отсутствует/пустой) | 2.1, 5.1 |
| NFR-1 (stdlib-only) | — (ограничение) | 1.1, 1.3 |
| NFR-2 (структурные проверки) | — (ограничение) | 2.1 |
| NFR-3 (детерминизм) | — (ограничение) | 1.1, 2.1 |
| NFR-4 (совместимость) | — (ограничение) | 5.1 |
| NFR-5 (fail-closed) | deterministic-flow: «Ворота SLA_SECTION_MISSING» (Scenario конфликта при неопределимом диффе — через текст Requirement) | 2.1 |

## 7. Риски реализации (к dev)

- Word-boundary матч сервисов по impact.md: id в slug-виде, кейсы совпадений со
  служебными словами ловить калибровочным прогоном (5.1) до вливания.
- Парсинг блока `## SLA`: тесты на тире разных видов (—, –, -, :) — единый класс
  символов в regex.
- git-дифф в sandbox CI: ci_local клонирует с origin — merge-base доступен; в
  тестах дифф эмулируется инициализацией локального git-репо с веткой main.
