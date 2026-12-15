# Design — sla-budgets-1 (Флоу 4)

> Исследование альтернатив — research.md (выборы до решений). Требования —
> requirements.md r1 (источник — PLAN-sla-budgets.md, решения Заказчика 2026-12-08).

## Decisions

- **D1. Схема `sla-budgets/1`** (FR-1, FR-3). `ops/sla/budgets.json`:
  ```json
  {
    "schema": "sla-budgets/1",
    "services": [
      {
        "id": "api",
        "probe": {"type": "http", "url": "https://…/health", "timeout_s": 2},
        "budgets": [
          {"metric": "availability", "target": {"percent": 99.9, "window_days": 30}, "tier": "probe"},
          {"metric": "latency_p99_ms", "target": {"ms": 500}, "tier": "probe"}
        ],
        "alerts": {"consecutive_failures": 3, "channel": "telegram:main"}
      }
    ]
  }
  ```
  Словари target по метрикам: availability → `percent` (0<x≤100) + `window_days`
  (целое >0); `latency_p95_ms`/`latency_p99_ms` → `ms` (>0); `throughput` → `rps`;
  `queue_ready_p95_s` → `seconds`; `backup_rpo_h` → `hours`; `rto_min` → `minutes`
  (все >0). Имена ключей target — «интерпретация СА» (ОВ-2). Правила:
  `id` — slug `[a-z0-9][a-z0-9_-]*`; `budgets` непустой; метрика в сервисе уникальна
  (ID бюджета детерминирован: `<service_id>/<metric>`); `probe` обязателен сервису,
  у которого есть бюджет tier=`probe` (http → `url`, tcp → `host`+`port`;
  `timeout_s` >0 обязателен всегда); `alerts` опционален (оба ключа или ни одного);
  неизвестные ключи/метрики/tier запрещены (strict); tier=`probe` допустим только
  метрикам `availability`, `latency_p95_ms`, `latency_p99_ms` (симметрия матрицы D2,
  ревью M-3). Числа target обязательны:
  `null`/отсутствие → невалидно (FR-3). В фабрике чисел нет ни в каком виде —
  только в проектах от Заказчика через БА.

- **D2. Матрица метрика×tier** (FR-2). Три ограничения плана плюс симметричное
  четвертое (ревью M-3: http/tcp-проба физически измеряет только доступность и
  латентность — бюджет `probe`-метрики без измерителя остался бы навсегда без
  доказательства, что обнуляет гарантию (в) замысла): `availability → probe`;
  `backup_rpo_h → drill`; `latency_p95_ms`, `latency_p99_ms →
  probe|ci-smoke|loadtest`; `tier=probe` — только метрикам `availability`,
  `latency_p95_ms`, `latency_p99_ms`. Прочие метрики (`throughput`,
  `queue_ready_p95_s`, `rto_min`) — любой tier, кроме `probe`. Семантика tier:
  `probe` — непрерывно доказывается prober'ом; `ci-smoke` — CI-смоук проекта;
  `drill` — восстановительный drill (RPO); `loadtest` — сценарий НТ в тестах
  проекта; наличие файла проверяет гейт SLA_BUDGETS_INVALID (D6 — у гейта есть
  контекст репо, валидатору это не передать), генератор не поставляется;
  `declared` — заявленный без доказательства (честная маркировка, не ошибка, кроме
  метрик с ограничением матрицы).

- **D3. Шаблон намеренно незаполненный** (FR-4). `templates/sla.budgets.template.json`
  — валидная структура схемы с `target: null` (research §6): установка `--with-sla`
  дает репо, у которого SLA-гейт красный до заведения чисел Заказчиком — это и есть
  механизм гарантии «SLA учтен». Проект, не ведущий SLA, удаляет файл → no-op (D9).
  `factory_init --with-sla` копирует шаблон → `<target>/ops/sla/budgets.json` и
  добавляет в установку `scripts/sla_budgets.py` + `scripts/sla_prober.py`;
  без флага ничего не ставится (явный выбор проекта, Won't requirements).
  Повторный прогон (`--with-sla`, включая `--force`) не перезаписывает существующий
  budgets.json: файл есть → шаг установки шаблона skip с предупреждением — числа —
  данные Заказчика, не каркас фабрики (ревью M-4: flow_check сам советует
  «обнови: factory_init --force» — молчаливая перезапись затерла бы заведенные
  числа). Устанавливаемые скрипты (валидатор/prober — код фабрики) при повторном
  прогоне обновляются.

- **D4. Один валидатор** (NFR-1/NFR-3). `scripts/sla_budgets.py`: `load(path) -> data`,
  `validate(data) -> list[str]` (человекочитаемые проблемы, [] = валидно). Импортируют
  flow_check (гейты) и sla_prober (pre-run-валидация: битый budgets.json → exit 2,
  пробы не стартуют). Парсер JSON stdlib; никаких зависимостей.

- **D5. Prober** (FR-5). `scripts/sla_prober.py`, CLI: `run [--budgets P] [--store P]`
  — один цикл: для каждого сервиса с probe — http GET (urllib, меряем успех/факт
  ответа и latency_ms) или tcp connect (socket); запись в SQLite `probes(ts, service,
  ok, latency_ms)`; ротация `DELETE … ts < now-90d` после записи; exit 0 даже при
  неудачных пробах (неудача — данные, не ошибка prober'а), exit 2 — внутренняя
  ошибка/невалидный budgets.json. `report [--window-days N] [--budgets P] [--store P]`
  — печатает по сервису: uptime % за окно, p95/p99 latency, вердикты по бюджетам
  tier=probe метрик availability/latency (то, что probe физически измеряет; бюджеты
  других tier — не его доказательство, это честность tier-модели), выход 1 при
  нарушении бюджета (включая consecutive_failures из alerts: N последних проб подряд
  неуспешны). Текст report — единственный «алертный» выход; маршрутизацию делает cron
  проекта по exit-коду (Отправку в каналы фабрика не делает — Won't).

- **D6. Гейты в flow_check** (FR-6, FR-7). Новая секция в `check()` рядом с
  существующими структурными правилами; работают по АКТИВНЫМ пакетам
  (`openspec/changes/*`, кроме `archive/` и `_*`), при наличии `ops/sla/budgets.json`.
  - `SLA_BUDGETS_INVALID` (FR-6): файл есть и `sla_budgets.validate` вернул проблемы →
    FLOW-ERROR списком проблем (до 5 в сообщении); плюс проверка с контекстом репо,
    которой у валидатора нет: бюджет tier=`loadtest` без файла `tests/**` с
    `loadtest` в имени → в перечень проблем (D2, ревью M-2). Отсутствующий
    файл/пустой `services` → no-op (fallback приоритетнее валидации — D7:
    чужая schema при пустом services молчит; неразбираемый JSON fallback не
    активирует → FLOW-ERROR).
  - `SLA_SECTION_MISSING` (FR-7): затронутые сервисы = id из budgets.json, встречающиеся
    в impact.md активного пакета word-boundary-матчем (`\b<id>\b`, регистр как в файле;
    research §7). Пересечение непусто → в design.md пакета обязан быть блок `## SLA`,
    в котором каждый бюджет каждого затронутого сервиса имеет строку трассировки
    `- <service_id>/<metric> — соблюдается|конфликт|не применим[ — <текст>]`:
    нет блока, нет ID, нет статуса → FLOW-ERROR. Статус «конфликт» → пакет обязан
    править `ops/sla/budgets.json`: `git merge-base HEAD origin/main` →
    `git diff --name-only <base> HEAD -- ops/sla/budgets.json` непуст; git/origin/main
    недоступны → FLOW-ERROR с честной причиной (fail-closed, NFR-5).
  - `SLA_REVIEW_MISSING` (FR-8): пакет в SLA-условии (пересечение D6 непусто) и
    `test-model/reviews/<change-id>/review-NNN-architecture.md` существует → актуальная
    итерация (максимальный NNN, семантика BUG-AF-RECHECK-003) обязана нести строку
    `SLA:` со значением `проверено` | `конфликт — <решение>` | `n/a`
    (regex `^SLA:\s*(проверено|n/a|конфликт\s*[—–-]\s*\S+)`, регистронезависимый
    ключ); иначе FLOW-ERROR. Ревью отсутствует вовсе → данная проверка no-op:
    порядок «spec → arch-review → impl» держат стадии манифеста, а для продуктовых
    дельт отсутствие approve-вердикта архитектора отдельно блокирует `dev_task`
    в flow_transition (J46) — дублирования запретов нет.
  - Коды регистрируются в `docs/CHANGELOG-gates.md`.

- **D7. Fallback I3** (FR-9). Нет `ops/sla/budgets.json` ИЛИ `services` пуст/отсутствует
  (в разобранном JSON) → все три SLA-правила молчат, независимо от прочих
  несоответствий файла (чужая schema, неизвестные ключи) — fallback приоритетнее
  валидации (ревью m-2, иначе R1 самопротиворечив). Неразбираемый JSON fallback
  не активирует (нельзя установить отсутствие сервисов) → FLOW-ERROR
  SLA_BUDGETS_INVALID. Фабрика сама budgets.json не несет → на ней гейты no-op
  (регресс зеленый; калибровка на реальных репо — задача 5.1).

- **D8. ОТКЛОНЕНИЕ ОТ ПЛАНА (интерпретация СА, на подтверждение ПМ — ОВ-1).**
  План (SLA_REVIEW_MISSING) называет `code-reviews/<change-id>/review-NNN-
  architecture.md`. Канон фабрики — `test-model/reviews/<change-id>/review-NNN-
  architecture.md`: такова зона роли architect в agents/roles.json (J65.1), так
  ищут ревью вердикт-ворота J46 flow_transition и `map_verdict_ok` flow_check.
  В этом пакете стадия arch-review = `pi:architect` — файл появится в каноне, и гейт
  по план-пути не нашел бы его никогда. Принят канон. Изменение — одна строка
  спецификации и одна строка гейта; при решении ПМ/Заказчика «оставить code-reviews»
  пакет правится адресно (но тогда зона архитектора — отдельное изменение).

- **D9. Совместимость и калибровка** (NFR-4). Существующие коды/правила flow_check
  не меняются; правки — только добавление. Порядок внедрения: валидатор + prober +
  шаблон → гейты → factory_init → docs; до негативных фикстур — зеленый flow_check на
  обоих реальных репо (план, калибровка ложных срабатываний).

## Risks

- Word-boundary матч impact.md может дать ложное пересечение (id сервиса случайно
  совпал со словом в impact). Митигировано: id — slug, калибровочный прогон до
  фикстур (D9); при реальных ложных срабатываниях — уточнение матчинга отдельным
  багфиксом (не эвристиками «хорошести»).
- Fail-closed по git (D6) требует origin/main в окружении ворот; в CI и на клонах
  раннера он есть. Проект без origin/main с SLA-условием и статусом «конфликт»
  получит честный FLOW-ERROR вместо молчаливого PASS — осознанно (NFR-5).
- Незаполненный шаблон делает свежий проект с `--with-sla` красным по gates до
  заведения чисел. Это заявленная гарантия, не дефект; гайд (4.1) объясняет путь
  «заведи числа или удали файл».

## Assumptions

- Проект может не вести SLA вовсе: budgets.json отсутствует — норма, не дефект
  (решение Заказчика «разные проекты — разные SLA»; проверено: fallback D7 следует
  из плана дословно).
- «Оба реальных репо» из плана = ekotov-wiki и child_bot (auto-school — на очереди
  конвейера; прогон по имеющимся клонам — задача 5.1, интерпретация СА).
- `origin/main` — база сравнения диффа пакета (прецедент всех план-файлов и
  pr_validate; проверено в репозитории: ветки pipeline/* сравниваются с main).

## SLA

На сам change sla-budgets-1 SLA-гейты не действуют: фабрика не несет
`ops/sla/budgets.json` (fallback D7, no-op). Блок заведен для dogfood-формата;
бюджеты на сам конвейер (доступность машины фабрики и т.п.) — отдельное решение
Заказчика, в этом change не входят.

## Rollout

Срез один, без флагов совместимости: артефакты и гейты входят в фабрику вместе
(задачи 1–5 tasks.md); в проекты — только через явный `factory_init --with-sla`
или ручное заведение budgets.json по гайду. Откат — revert ветки: гейты добавляющие,
back-compat-миграций нет.
