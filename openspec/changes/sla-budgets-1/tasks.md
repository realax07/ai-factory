# Tasks: sla-budgets-1

> Трассировка: FR-N/NFR-N requirements.md → Requirement спек-дельт (specs/artifacts,
> specs/deterministic-flow) → задачи ниже. Механика гейтов — design D1–D9.
> Типы работ: [code] [tests] [docs] [infra].

- [x] 1.1 [code][tests] Валидатор схемы: `scripts/sla_budgets.py` — `load(path)`,
      `validate(data) -> list[str]` по design D1/D2: словари target по метрикам
      (null/отсутствие = проблема, FR-3), матрица availability→probe, backup_rpo_h→drill,
      latency_p95_ms/latency_p99_ms→probe|ci-smoke|loadtest, tier=probe — только
      availability/latency (M-3), уникальность метрики
      в сервисе и ID `<service_id>/<metric>` (FR-1), slug id, strict-ключи, probe
      обязателен при бюджет tier=probe, alerts оба-или-ничего. Валидатор — чисто
      data-level: файлы репо (tests/**, loadtest-сценарии) он не видит и не проверяет —
      эта проверка в гейте 2.1 (M-2). Тесты
      `tests/unit/test_sla_budgets_schema.py` — таблично: валидный файл, бюджет без
      target, availability tier=declared, RPO tier=drill OK, дубликат метрики, битый
      tier, probe при tier=probe отсутствует, throughput с tier=probe (M-3).
      Критерий: `python3 -m pytest
      tests/unit/test_sla_budgets_schema.py -q` зеленый.
      Трассировка: FR-1, FR-2, FR-3; R1, R2.
- [x] 1.2 [code][tests] Шаблон `templates/sla.budgets.template.json` — структура
      схемы с `target: null` (design D3, чисел в фабрике нет); примеры бюджетов в
      шаблоне соблюдают матрицу D2 (tier=probe — только availability/latency, M-3);
      пояснения матрицы — в гайде 4.1, не служебными ключами в JSON (strict);
      тест в
      `test_sla_budgets_schema.py`: шаблон грузится как JSON, validate на нем возвращает
      проблемы (незаполненный не проходит — форс заведения чисел, FR-4).
      Критерий: тест шаблона зеленый.
      Трассировка: FR-4; R3. Зависимость: после 1.1.
      > impl 2026-12-15 (dev): шаблон вне зоны dev — zone-guard BLOCK (журнал
      sla-budgets-1, 09:39Z), ставит ПМ (или пере-делегация с зоной templates).
      Верифицированный черновик содержимого (validate: ровно проблемы
      «target не задан», FR-3/FR-4) — в отчете impl-стадии; тесты 1.2/3.1 —
      skipif до появления файла, снимутся автоматически.
      > impl 2026-12-15 (dev, цикл 2): templates/** по-прежнему вне зоны dev
      (zone-guard не обходился); верифицированный черновик передан ПМу ФАЙЛОМ —
      feature/sla-budgets-1/sla.budgets.template.draft.json + README с инструкцией
      (валидатор на черновике: ровно 3 проблемы «target не задан», иных нет;
      матрица D2 соблюдена, чисел SLA нет — timeout_s/consecutive_failures —
      конфиг проб/алертов, не бюджеты). После размещения ПМом файл 3 skipif-теста
      снимаются автоматически.
      > impl 2026-12-15 (dev, цикл 3 — закрытие хвостов ПМ): шаблон размещен
      ПМом (bc78d7e), дословно равен верифицированному черновику (diff пуст);
      validate → ровно 3 проблемы «target не задан» (FR-3/FR-4), матрица D2/M-3
      не нарушена; 3 skipif-теста снялись автоматически — SLA-набор 91 passed/
      0 skipped, полный tests/unit 1596 passed/0 skipped, openspec validate
      --strict 6/6. Чекбокс не отмечен сознательно: J10 требует approve-ревью
      по review-mapping.json, маппинг (code-reviews/** — вне зоны dev) покрывает
      только 1.1/1.3/3.1 — расширение маппинга (или ревью-итерация по 1.2/2.1)
      ставит ПМ; критерии задачи по существу выполнены.
- [x] 1.3 [P] [code][tests] Prober `scripts/sla_prober.py` (design D5): CLI
      `run [--budgets P] [--store P]` (http GET/tcp connect stdlib, SQLite
      `probes(ts, service, ok, latency_ms)`, ротация 90 дней, exit 0/2),
      `report [--window-days N] [--budgets P] [--store P]` (uptime %, p95/p99,
      вердикты по бюджетам tier=probe availability/latency, consecutive_failures из
      alerts, exit 0/1/2), pre-run валидация через sla_budgets (битый файл → exit 2).
      Тесты `tests/unit/test_sla_prober.py`: пробы на локальном http.server/socket и
      инъекцией probe-функций, оконные агрегаты, exit-коды. Критерий: pytest зеленый.
      Трассировка: FR-5; NFR-1. Зависимость: после 1.1.
- [x] 2.1 [P] [code][tests] Гейты в `scripts/flow_check.py` (design D6/D7):
      SLA_BUDGETS_INVALID (валидатор + проверка контекста репо: бюджет tier=loadtest
      без файла `tests/**` с `loadtest` в имени → FLOW-ERROR, M-2),
      SLA_SECTION_MISSING (word-boundary пересечение impact.md ×
      budgets.json; блок `## SLA`: блок/ID/статус; «конфликт» требует правки
      ops/sla/budgets.json в диффе vs merge-base origin/main, fail-closed без git),
      SLA_REVIEW_MISSING (строка `SLA:` в актуальной итерации
      test-model/reviews/<change>/review-NNN-architecture.md; ревью нет → no-op);
      fallback: budgets.json отсутствует/пуст → все молчат, приоритет fallback над
      валидацией (m-2: чужая schema при пустом services — молчание); неразбираемый
      JSON → FLOW-ERROR. Коды — в
      `docs/CHANGELOG-gates.md`. Тесты `tests/unit/test_sla_gates.py` — все негативные
      фикстуры плана на fixture-репо (tmp_path): битый tier; без target; availability
      tier=declared; пересечение без `## SLA`; блок без ID затронутых бюджетов;
      «конфликт» без правки budgets.json; «конфликт» с правкой — PASS; review без
      строки `SLA:`; review со строкой — PASS; нет budgets.json → молчание; фабрика
      (без budgets.json) — молчание; tier=loadtest без файла tests/** с loadtest в
      имени → SLA_BUDGETS_INVALID, с файлом — PASS (M-2); чужая schema + пустой
      services → молчание (m-2). Критерий: pytest зеленый,
      `python3 scripts/flow_check.py .` на фабрике OK.
      Трассировка: FR-6, FR-7, FR-8, FR-9; R4, R5, R6. Зависимость: после 1.1
      (импорт валидатора).
      > impl 2026-12-15 (dev): гейты + негативные фикстуры в зоне — готово
      (SLA-тесты 77 passed, flow_check . = OK); строка кодов SLA_* в
      docs/CHANGELOG-gates.md — вне зоны dev, ставит ПМ. Красного теста без
      строки нет: сканер J65 (test_j65_gates_changelog) SLA-коды не ловит —
      проверено прогоном.
      > impl 2026-12-15 (dev): чекбоксы 1.1–3.1 не отмечены сознательно —
      гейт J10 (закрытые dev-задачи требуют approve code-review) покраснил
      бы flow-gate-2, который в манифесте стоит ДО review-code; отметить
      после approve ревью.
      > impl 2026-12-15 (dev, цикл 2 — доработка по review-impl-001 «Вернуть»,
      тот же dev): major #1 исправлен — sla_budgets._validate_budget: нестроковая/
      unhashable метрика — проблема «не строка», не TypeError (гейт сохраняет
      формат FLOW-ERROR, prober — exit 2 без проб, ложного «алертного» exit 1
      нет); minor #2 — SLA_REVIEW_LINE_RE: регистронезависим только ключ SLA:,
      значение case-sensitive (design D6); minor #3 — поиск сценария НТ сужен
      к имени файла (basename): «loadtest» только в имени каталога не
      засчитывается (спека: «файл с loadtest в имени»); minor #4 — перцентили
      p95/p99 report — только по успешным пробам (латентность неуспешной — время
      до ошибки, не latency сервиса), выбор зафиксирован в докстрингах (гайд 4.1
      писать по нему). Новые фикстуры: unhashable metric (валидатор/гейт/prober
      exit 2), регистр строки SLA (sLa: проходит, ПРОВЕРЕНО — нет),
      loadtest-только-в-каталоге, перцентили по успешным + ноль успешных.
      Прогоны: SLA-набор 88 passed/3 skipped; tests/unit 1593 passed/3 skipped;
      flow_check . = OK; openspec validate --strict = 6 passed. Чекбоксы —
      после approve review-impl-002.
      > impl 2026-12-15 (dev, цикл 3 — закрытие хвостов ПМ): строка кодов SLA_*
      в docs/CHANGELOG-gates.md размещена ПМом (bc78d7e, раздел sla-budgets-1);
      approve review-impl-002 прямо называет 2.1 готовой к приемке («в части
      задач 1.1/1.3/2.1/3.1»). Прогоны цикла: SLA-набор 91 passed/0 skipped,
      tests/unit 1596 passed/0 skipped, flow_check . = OK, openspec validate
      --strict 6/6. Чекбокс не отмечен сознательно — та же причина J10/маппинг,
      что у 1.2 (примечание к 1.2, цикл 3): маппинг ревью 2.1 не покрывает.
- [x] 3.1 [P] [code][infra] `scripts/factory_init.py`: флаг `--with-sla` — копия
      шаблона в `<target>/ops/sla/budgets.json`, установка `scripts/sla_budgets.py`,
      `scripts/sla_prober.py` (в перечень устанавливаемых файлов); без флага — ничего;
      существующий budgets.json не перезаписывается (включая `--force`) — skip с
      предупреждением, числа Заказчика сохраняются (M-4, design D3); устанавливаемые
      скрипты при повторном прогоне обновляются.
      Тест `tests/unit/test_sla_factory_init.py`: с флагом файлы на месте и
      budgets.json = шаблон; без флага SLA-файлов нет; повторный прогон с заполненным
      числами budgets.json → файл не изменен (числа на месте), скрипты обновлены
      (фикстура re-run, M-4). Критерий: pytest зеленый;
      factory_init --help показывает --with-sla.
      Трассировка: FR-4; R3. Зависимость: после 1.2/1.3 (файлы существуют).
- [x] 4.1 [docs] Док-волна: `docs/guides/sla-budgets.md` — как завести числа
      (от Заказчика через БА, в ops/sla/budgets.json), tier-модель и матрица,
      запуск prober (`run`/`report`, крон-пример, exit-коды для алертов), формат
      блока `## SLA` в design.md и строки `SLA:` в architecture-ревью; README фабрики:
      строка в таблицу артефактов (`ops/sla/budgets.json`, шаблон) и в таблицу scripts
      (`sla_budgets.py`, `sla_prober.py`). Критерий: гайд существует, ссылки из README
      открываются (пути точны), команды гайда совпадают с CLI 1.3.
      Трассировка: FR-4, FR-5; R3. Зависимость: после 2.1/3.1 (коды и CLI стабильны).
- [x] 4.2 [P] [docs] Актуализация `factory-map.html` после impl (ревью m-1):
      панель «Машина ворот (scripts/)» — добавить `sla_budgets.py`, `sla_prober.py`
      и коды SLA_BUDGETS_INVALID/SLA_SECTION_MISSING/SLA_REVIEW_MISSING (по
      `docs/CHANGELOG-gates.md`), обновить счетчик скриптов (36 → факт после 2.1/3.1).
      Внимание ПМ: файл не в зонах agents/roles.json — при делегировании выдать
      зону `factory-map.html` явно (зона задачи, правило 4) или править самому ПМ.
      Критерий: панель ворот и счетчик соответствуют фактическому состоянию репо.
      Трассировка: — (док-сопровождение, новой функциональности не вводит).
      Зависимость: после 2.1 и 3.1; параллельно 4.1 (файлы не пересекаются).
- [x] 5.1 [tests] Калибровка и регресс: `python3 scripts/flow_check.py .` на фабрике;
      flow_check на клонах реальных репо без budgets.json — SLA-гейты молчат
      (NFR-4, калибровка ложных срабатываний, design D9); полный
      `python3 -m pytest tests/unit -q`; `python3 scripts/ci_local.py`.
      Критерий: все четыре прогона зеленые, вывод в отчете стадии.
      Трассировка: FR-9; NFR-4. Зависимость: после 2.1–4.1.
- [x] 6.1 [docs] Ревью до approve (arch-review стадии манифеста; строка `SLA:` в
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
  (README + гайд), после стабилизации CLI (1.3) и кодов гейтов (2.1); 4.2 ∥ 4.1
  (factory-map.html vs docs/README — файлы не пересекаются), после 2.1/3.1.
- Зависимости: 1.1 → {1.2, 1.3, 2.1}; {1.2, 1.3} → 3.1; {2.1, 3.1} → {4.1, 4.2} → 5.1.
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
