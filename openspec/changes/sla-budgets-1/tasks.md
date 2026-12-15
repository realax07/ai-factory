# Tasks: sla-budgets-1

> Трассировка: FR-N/NFR-N requirements.md → Requirement спек-дельт (specs/artifacts,
> specs/deterministic-flow) → задачи ниже. Механика гейтов — design D1–D9.
> Типы работ: [code] [tests] [docs] [infra].

- [ ] 1.1 [code][tests] Валидатор схемы: `scripts/sla_budgets.py` — `load(path)`,
      `validate(data) -> list[str]` по design D1/D2: словари target по метрикам
      (null/отсутствие = проблема, FR-3), матрица availability→probe, backup_rpo_h→drill,
      latency_p95_ms/latency_p99_ms→probe|ci-smoke|loadtest (FR-2), уникальность метрики
      в сервисе и ID `<service_id>/<metric>` (FR-1), slug id, strict-ключи, probe
      обязателен при бюджет tier=probe, alerts оба-или-ничего. Тесты
      `tests/unit/test_sla_budgets_schema.py` — таблично: валидный файл, бюджет без
      target, availability tier=declared, RPO tier=drill OK, дубликат метрики, битый
      tier, probe при tier=probe отсутствует. Критерий: `python3 -m pytest
      tests/unit/test_sla_budgets_schema.py -q` зеленый.
      Трассировка: FR-1, FR-2, FR-3; R1, R2.
- [ ] 1.2 [code][tests] Шаблон `templates/sla.budgets.template.json` — структура
      схемы с `target: null` (design D3, чисел в фабрике нет); тест в
      `test_sla_budgets_schema.py`: шаблон грузится как JSON, validate на нем возвращает
      проблемы (незаполненный не проходит — форс заведения чисел, FR-4).
      Критерий: тест шаблона зеленый.
      Трассировка: FR-4; R3. Зависимость: после 1.1.
- [ ] 1.3 [P] [code][tests] Prober `scripts/sla_prober.py` (design D5): CLI
      `run [--budgets P] [--store P]` (http GET/tcp connect stdlib, SQLite
      `probes(ts, service, ok, latency_ms)`, ротация 90 дней, exit 0/2),
      `report [--window-days N] [--budgets P] [--store P]` (uptime %, p95/p99,
      вердикты по бюджетам tier=probe availability/latency, consecutive_failures из
      alerts, exit 0/1/2), pre-run валидация через sla_budgets (битый файл → exit 2).
      Тесты `tests/unit/test_sla_prober.py`: пробы на локальном http.server/socket и
      инъекцией probe-функций, оконные агрегаты, exit-коды. Критерий: pytest зеленый.
      Трассировка: FR-5; NFR-1. Зависимость: после 1.1.
- [ ] 2.1 [P] [code][tests] Гейты в `scripts/flow_check.py` (design D6/D7):
      SLA_BUDGETS_INVALID, SLA_SECTION_MISSING (word-boundary пересечение impact.md ×
      budgets.json; блок `## SLA`: блок/ID/статус; «конфликт» требует правки
      ops/sla/budgets.json в диффе vs merge-base origin/main, fail-closed без git),
      SLA_REVIEW_MISSING (строка `SLA:` в актуальной итерации
      test-model/reviews/<change>/review-NNN-architecture.md; ревью нет → no-op);
      fallback: budgets.json отсутствует/пуст → все молчат. Коды — в
      `docs/CHANGELOG-gates.md`. Тесты `tests/unit/test_sla_gates.py` — все негативные
      фикстуры плана на fixture-репо (tmp_path): битый tier; без target; availability
      tier=declared; пересечение без `## SLA`; блок без ID затронутых бюджетов;
      «конфликт» без правки budgets.json; «конфликт» с правкой — PASS; review без
      строки `SLA:`; review со строкой — PASS; нет budgets.json → молчание; фабрика
      (без budgets.json) — молчание. Критерий: pytest зеленый,
      `python3 scripts/flow_check.py .` на фабрике OK.
      Трассировка: FR-6, FR-7, FR-8, FR-9; R4, R5, R6. Зависимость: после 1.1
      (импорт валидатора).
- [ ] 3.1 [P] [code][infra] `scripts/factory_init.py`: флаг `--with-sla` — копия
      шаблона в `<target>/ops/sla/budgets.json`, установка `scripts/sla_budgets.py`,
      `scripts/sla_prober.py` (в перечень устанавливаемых файлов); без флага — ничего.
      Тест `tests/unit/test_sla_factory_init.py`: с флагом файлы на месте и
      budgets.json = шаблон; без флага SLA-файлов нет. Критерий: pytest зеленый;
      factory_init --help показывает --with-sla.
      Трассировка: FR-4; R3. Зависимость: после 1.2/1.3 (файлы существуют).
- [ ] 4.1 [docs] Док-волна: `docs/guides/sla-budgets.md` — как завести числа
      (от Заказчика через БА, в ops/sla/budgets.json), tier-модель и матрица,
      запуск prober (`run`/`report`, крон-пример, exit-коды для алертов), формат
      блока `## SLA` в design.md и строки `SLA:` в architecture-ревью; README фабрики:
      строка в таблицу артефактов (`ops/sla/budgets.json`, шаблон) и в таблицу scripts
      (`sla_budgets.py`, `sla_prober.py`). Критерий: гайд существует, ссылки из README
      открываются (пути точны), команды гайда совпадают с CLI 1.3.
      Трассировка: FR-4, FR-5; R3. Зависимость: после 2.1/3.1 (коды и CLI стабильны).
- [ ] 5.1 [tests] Калибровка и регресс: `python3 scripts/flow_check.py .` на фабрике;
      flow_check на клонах реальных репо без budgets.json — SLA-гейты молчат
      (NFR-4, калибровка ложных срабатываний, design D9); полный
      `python3 -m pytest tests/unit -q`; `python3 scripts/ci_local.py`.
      Критерий: все четыре прогона зеленые, вывод в отчете стадии.
      Трассировка: FR-9; NFR-4. Зависимость: после 2.1–4.1.
- [ ] 6.1 [docs] Ревью до approve (arch-review стадии манифеста; строка `SLA:` в
      architecture-ревью — dogfood R6); архивация change (дельты в
      openspec/specs/{artifacts,deterministic-flow}, пакет → changes/archive/).

## Рекомендации к нарезке

- **НЕЛЬЗЯ делить 2.1**: три гейта — одна зона `scripts/flow_check.py` + общие
  fixture-хелперы тестов; дробление даст коллизию worktree на одном файле (прецедент
  3.2/4.1).
- **НЕЛЬЗЯ делить 1.1**: валидатор — единый контракт `validate()`, тесты табличные
  в одном файле.
- **[P] 1.2 ∥ 1.3** после 1.1 (файлы не пересекаются); **[P] 2.1 ∥ 3.1** после
  1.1–1.3 (`flow_check.py` vs `factory_init.py` — разные зоны); 4.1 — одна сессия
  (README + гайд), после стабилизации CLI (1.3) и кодов гейтов (2.1).
- Зависимости: 1.1 → {1.2, 1.3, 2.1}; {1.2, 1.3} → 3.1; {2.1, 3.1} → 4.1 → 5.1.
- Данные/контракты раньше логики: 1.1 (валидатор = контракт схемы) до всех потребителей.

## План тестовых прогонов (J32)

| Прогон | Набор | Команда | Стенд | ~Длительность |
|---|---|---|---|---|
| 1. unit | только новые SLA-тесты | `python3 -m pytest tests/unit/test_sla_budgets_schema.py tests/unit/test_sla_prober.py tests/unit/test_sla_gates.py tests/unit/test_sla_factory_init.py -q` | не нужен (tmp_path, локальный сокет) | ~1 мин |
| 2. unit-регресс | весь tests/unit | `python3 -m pytest tests/unit -q` | не нужен | ~5 мин |
| 3. ci_local | сьют + flow_check как в CI | `python3 scripts/ci_local.py` | клон depth 1 | ~10 мин |
| 4. калибровка | flow_check на реальных репо | `python3 scripts/flow_check.py <clone>` ×2 (ekotov-wiki, child_bot) | клоны проектов | ~1 мин |

Каждый прогон — отдельная делегация-раннер; прогоны 1–2 не требуют стенда, прогон 4
делает ПМ и передает пути клонов файлом.
