# PLAN-sla-budgets: SLA-бюджеты как машинный артефакт конвейера

**Флоу: 4** (обслуживание фабрики; прецедент PLAN-executor-swap-skill). Код движка
ворот меняется адресно (новые структурные проверки flow_check), модель зон/делегаций не меняется.

## Решения Заказчика (2026-12-08, дословно)

- «Меня интересует чтобы в новых фабриках или при апдейтах были именно гарантии перехода на pi агентов, а не delegate task» → констатировано существующим MODEL_ENFORCE/executor_watchdog/раннером, new change не требуется.
- «может нам добавить архитектору контекст касаемо SLA сервиса… p99 95 и прочее» → промпты БА/СА/архитектора дополнены (коммит 0830b9b, в этой ветке).
- «Подумай только хорошенько, какие SLA заложить и как их держать. Возможно это не .md а что то более статичное» → механизм ниже; числа не заводятся в фабрике.
- «Мы фабрику тюним. Там разные проекты могут быть и разные SLA. Не надо завязываться на текущие проекты» → generic-механизм, дефолтных чисел нет.
- Гарантии: (1) SLA учитывался в проектировании; (2) ревью change-пакета на предмет SLA; (3) НТ опционален — доказательные уровни. → «давай».

## Цель

SLA-бюджеты проекта — машинный артефакт (JSON-данные, не проза), который
(а) гарантируется учтенным в проектировании, (б) гарантированно ревьюится
архитектором, (в) честно маркируется по доказательному уровню. Фабрика
поставляет схему, шаблон, prober и ворота; числа живут только в проектах
и приходят от Заказчика через БА.

## Состав

1. **Схема `sla-budgets/1` + шаблон `templates/sla.budgets.template.json`**
   (factory_init копирует в `<target>/ops/sla/budgets.json` при `--with-sla`).
   Сервисы: id, probe (type http/tcp, url/host, timeout), metrics
   (availability %/window, latency_p95/p99_ms, throughput, queue_ready_p95_s,
   backup_rpo_h, rto_min), alerts (consecutive_failures, channel), и
   **validation tier на каждом бюджете**: `probe` | `ci-smoke` | `drill` |
   `loadtest` | `declared`. Схема отсекает несоответствия (availability —
   только probe; RPO — только drill; латентность — probe/ci-smoke/loadtest).
   Никаких дефолтных чисел: без явного target схему валидатор отклоняет.
2. **`scripts/sla_prober.py`** (stdlib-only, generic): читает budgets.json
   проекта → HTTP/TCP пробы → rolling-хранилище (SQLite/JSONL, 90 дней) →
   подкоманды `run` (один цикл проб — для cron) и `report` (uptime/перцентили
   за окно, выход 1 при нарушении бюджета — для алертов).
3. **Ворота flow_check (структурные, в стиле existing rules)**:
   - `SLA_BUDGETS_INVALID`: ops/sla/budgets.json есть, но не по схеме/без target → FLOW-ERROR.
   - `SLA_SECTION_MISSING`: пересечение «сервисы impact.md × сервисы budgets.json»
     непусто, а в design.md пакета нет блока `## SLA` с трассировкой бюджетов
     (ID + статус `соблюдается/конфликт/не применим`) → FLOW-ERROR. Конфликт со
     статусом «пересмотр SLA» без правки budgets.json в диффе пакета → FLOW-ERROR.
   - `SLA_REVIEW_MISSING`: пакет в SLA-условии (гейт выше), а в
     code-reviews/<change-id>/review-NNN-architecture.md нет строки
     `SLA: проверено|конфликт — <решение>|n/a` → FLOW-ERROR.
   - Пустой/отсутствующий budgets.json → все SLA-ворота no-op (правило fallback-корпуса, I3).
4. **factory_init**: шаг установки каркаса (шаблон + prober), включение
   sla_prober в COPY_FILES; README фабрики — строка в таблицу артефактов.
5. **Док-волна**: docs/guides/sla-budgets.md (кратко: как заводить числа,
   tier-модель, как гонять prober/cron), README-таблица.

## Негативные фиксчуры (обязательны, уроки J10/I3)

- budgets.json без target / битый tier / availability с tier=declared → SLA_BUDGETS_INVALID.
- impact затрагивает сервис с бюджетами, design без `## SLA` → SLA_SECTION_MISSING;
  design с `## SLA`, но без ID затронутых бюджетов → тоже.
- Статус «конфликт → пересмотр SLA», дифф не трогает budgets.json → FLOW-ERROR.
- review-файл без `SLA:` строки при активном SLA-условии → SLA_REVIEW_MISSING.
- Проект без budgets.json → все ворота молчат (зеленый прогон обоих реальных репо
  до негативной фикстуры — калибровка ложных срабатываний).

## Ничего не делаем

- Нагрузочное тестирование НЕ встраивается в ворота как обязательное: tier
  `loadtest` — явный выбор проекта; при нем гейт требует наличия сценария НТ в
  тестах (файл), но фабрика не поставляет генератор нагрузки.
- Числа SLA в фабрике не появляются ни в каком виде.
- Контентных эвристик «хороший ли SLA-блок» — только структурные проверки.

```yaml
pipeline:
  package: sla-budgets-1
  flow: 4
  gate_env_strip: []
  stages:
    - id: spec
      run: pi:sa
      task: ДОРАБОТКА по return review-001-architecture.md (в worktree, M-1..M-4 + m-1/m-2): M-1 ADDED Requirement prober (run/report/exit-коды/ротация 90d) в дельту artifacts + строка sdd §6; M-2 проверку tier=loadtest→файл tests/** назначить гейту SLA_BUDGETS_INVALID (design D6, sdd §3.4, задача 2.1 фикстура); M-3 tier=probe только availability/latency_p95/p99 (D1/D2, валидатор, шаблон, фикстура); M-4 budgets.json не перезаписывается factory_init даже при --force (D3, задача 3.1, фикстура re-run); m-1 пункт tasks на factory-map.html; m-2 фраза приоритета fallback в R1
    - id: flow-gate
      run: gate:python3 scripts/flow_check.py .
    - id: arch-review
      run: pi:architect
      task: ПОВТОРНОЕ ревью после доработки return — только диф-граница находок review-001 (M-1..M-4, m-1/m-2), вердикт в test-model/reviews/sla-budgets-1/review-002-architecture.md (append-only), строка SLA: обязательна
    - id: impl
      run: pi:dev
      task: реализовать задачи tasks.md — шаблон templates/sla.budgets.template.json, scripts/sla_prober.py, factory_init (каркас ops/sla), гейты SLA_* в flow_check, негативные фикстуры, тесты
    - id: flow-gate-2
      run: gate:python3 scripts/flow_check.py .
    - id: review-code
      run: pi:code-reviewer
      task: ревью диффа стадии impl по осям code-review
    - id: qa-cases
      run: pi:qa-case-author
      task: ДОРАБОТКА по return review-003-qa-cases.md — файлы в test-model/new/sla-budgets-1/ (возвращены из approved решением ПМ): добавить TC-SLA-028 (чужая schema + непустой services → SLA_BUDGETS_INVALID), TC-SLA-029 (RPO вне матрицы), minors TC-002/006/008; объем 7 Requirements / 29 кейсов; CHK-трассировка rule 6
    - id: qa-review
      run: pi:qa-case-reviewer
      task: ПОВТОРНОЕ ревью (итерация 004) по диф-границе review-003 → одобрить → перенос в test-model/approved/sla-budgets-1/ (зона ревьюера). Партия H3: 29 файлов TC-SLA-001..029 в test-model/new/sla-budgets-1/ (доработаны 002/006/008, новые 028/029); верификация ПМ 24429d4, tests/unit 1596 passed, flow_check OK.
    - id: qa-auto
      run: pi:qa-automation
      task: автотесты по approved-кейсам (TC-трассировка; существующие tests/unit/test_sla_* сверить с кейсами, дотянуть покрытие)
    - id: qa-gate
      run: gate:python3 -m pytest tests/unit -q
    - id: regress-final
      run: pi:regress-runner
      task: flowctl regress --change sla-budgets-1 --final --timeout 1800 (артефакт test-model/regress/sla-budgets-1/regress-final.md)
    - id: spec-delta
      run: pi:sa
      task: мини-дельта спеки sla-budgets-1 (BL-SLA-01) — добавить сценарии MUST-веток: чужая schema + непустой services → SLA_BUDGETS_INVALID; неразбираемый JSON → SLA_BUDGETS_INVALID; нет git → fail-closed (factory_init lock WARNING, init не проваливается); RPO вне drill → отказ валидатора; scenariosGiven/Then по канону
    - id: flow-gate-4
      run: gate:python3 scripts/flow_check.py .
    - id: qa-trace
      run: pi:qa-case-author
      task: поднять трассировки TC-SLA-028/029 до Scenario уровня (сценарии из мини-дельты); test-model/new/ → ревью итерация 005
    - id: qa-review-005
      run: pi:qa-case-reviewer
      task: ревью трассировок TC-028/029 (диф-граница) → одобрить → перенос в approved/
    - id: regress-final2
      run: pi:regress-runner
      task: flowctl regress --change sla-budgets-1 --final --timeout 1800 (спека менялась — свежесть)
    - id: pm-accept-2
      run: hermes:pm
```

## Журнал раннера

- 2026-12-15T08:39:31Z | stage spec | pi:sa | ok
- 2026-12-15T08:43:52Z | stage flow-gate | gate:python3 scripts/flow_check.py | STOP (gate exit 2)
- 2026-12-15T08:46:21Z | stage flow-gate | gate:python3 scripts/flow_check.py . | ok
- 2026-12-15T08:55:25Z | stage arch-review | pi:architect | ok
- 2026-12-15T08:55:25Z | stage impl | pi:dev | STOP (ворота входа: flowctl prepare chore_task: DENY (PLAN_RELEASE_MISSING: план релиза не найден (Флоу 4): ни одного из: /home/openclaw/ai-factory-worktrees/pipeline-sla-budgets-1-90a9d05a/PLAN-sla-budgets-1.md (J41/J43.1; правило фабрики: релиз стартует с плана ПМ, СА лишь детализирует; легкий план Флоу 2/4: цель, строка «Флоу: N», зоны записи, критерий приемки); INVALID_GATE: изменение защищенных путей (openspec/changes/sla-budgets-1/tasks.md, contracts/**) требует [pipeline]-маркер в subject (J3; pm_bounds_check; ТЗ 03 п.5)))
- 2026-12-15T11:19:21Z | stage spec | pi:sa | STOP (ворота входа: session_check reserve: ZONE_CONFLICT (deleg-92df569b25354ed1 (ai-factory/needs_attention): паттерн 'openspec/changes/sla-budgets-1/tasks.md' пересекается с 'openspec/changes/sla-budgets-1/tasks.md'))
- 2026-12-15T11:24:02Z | stage spec | pi:sa | ok
- 2026-12-15T11:24:03Z | stage flow-gate | gate:python3 scripts/flow_check.py . | ok
- 2026-12-15T11:31:15Z | stage arch-review | pi:architect | ok
- 2026-12-15T11:40:27Z | stage impl | pi:dev | ok
- 2026-12-15T11:40:27Z | stage flow-gate-2 | gate:python3 scripts/flow_check.py . | ok
- 2026-12-15T11:50:00Z | stage review-code | pi:code-reviewer | ok
- 2026-12-15T12:02:42Z | stage qa-cases | pi:qa-case-author | ok
- 2026-12-15T12:16:52Z | stage qa-review | pi:qa-case-reviewer | ok
- 2026-12-15T12:18:40Z | stage qa-auto | pi:qa-automation | ok
- 2026-12-15T12:22:43Z | stage qa-gate | gate:python3 -m pytest tests/unit -q | ok
- 2026-12-15T12:27:53Z | stage regress-final | pi:regress-runner | ok
- 2026-12-15T12:27:53Z | stage pm-accept | hermes:pm | ЖДУ ПМ (стоп-точка)
- 2026-12-15T12:37:46Z | stage qa-cases | pi:qa-case-author | STOP (git add стадии не выполнен: The following paths are ignored by one of your .gitignore files:
SESSION.md
hint: Use -f if you really want to add them.
hint: Turn this message off by running
hint: "git config advice.addIgnoredFile false")
- 2026-12-15T12:45:50Z | stage qa-cases | pi:qa-case-author | STOP (ворота выхода: session_check check: SESSION_MD_MISSING (SESSION_MD_MISSING: /home/openclaw/ai-factory-worktrees/pipeline-sla-budgets-1-90a9d05a/SESSION.md отсутствует (маркер сессии, session_worktree.sh)))
- 2026-12-15T12:51:13Z | stage qa-review | pi:qa-case-reviewer | STOP (ворота выхода: session_check check: SESSION_MD_MISSING (SESSION_MD_MISSING: /home/openclaw/ai-factory-worktrees/pipeline-sla-budgets-1-90a9d05a/SESSION.md отсутствует (маркер сессии, session_worktree.sh); OUT_OF_ZONE: измененные пути вне разрешенной зоны: test-model/new/sla-budgets-1/TC-SLA-001.md, test-model/new/sla-budgets-1/TC-SLA-002.md, test-model/new/sla-budgets-1/TC-SLA-003.md, test-model/new/sla-budgets-1/TC-SLA-004.md, test-model/new/sla-budgets-1/TC-SLA-005.md, test-model/new/sla-budgets-1/TC-SLA-006.md, test-model/new/sla-budgets-1/TC-SLA-007.md, test-model/new/sla-budgets-1/TC-SLA-008.md, test-model/new/sla-budgets-1/TC-SLA-009.md, test-model/new/sla-budgets-1/TC-SLA-010.md, test-model/new/sla-budgets-1/TC-SLA-011.md, test-model/new/sla-budgets-1/TC-SLA-012.md, test-model/new/sla-budgets-1/TC-SLA-013.md, test-model/new/sla-budgets-1/TC-SLA-014.md, test-model/new/sla-budgets-1/TC-SLA-015.md, test-model/new/sla-budgets-1/TC-SLA-016.md, test-model/new/sla-budgets-1/TC-SLA-017.md, test-model/new/sla-budgets-1/TC-SLA-018.md, test-model/new/sla-budgets-1/TC-SLA-019.md, test-model/new/sla-budgets-1/TC-SLA-020.md))
- 2026-12-15T12:58:08Z | stage qa-review | pi:qa-case-reviewer | STOP (ворота выхода: session_check check: SESSION_MD_MISSING (SESSION_MD_MISSING: /home/openclaw/ai-factory-worktrees/pipeline-sla-budgets-1-90a9d05a/SESSION.md отсутствует (маркер сессии, session_worktree.sh)))

---
2026-12-15 | волна sla-budgets-1 закрыта | merge 79e5831 | стадии: spec/arch-review/impl/review-code/qa-cases/qa-review/qa-auto/regress-final — все done; regress-final PASS (HEAD f2e4860); manual runs (qa-cases 12:44, qa-review 12:50, regress 13:05) задиспатчены ПМ после STOP-ов — признаны исполненными
- 2026-12-15T19:02:28Z | stage qa-review | pi:qa-case-reviewer | STOP (git add стадии не выполнен: The following paths are ignored by one of your .gitignore files:
SESSION.md
hint: Use -f if you really want to add them.
hint: Turn this message off by running
hint: "git config advice.addIgnoredFile false")
- 2026-12-15T19:06:13Z | stage qa-review | pi:qa-case-reviewer | STOP (git add стадии не выполнен: The following paths are ignored by one of your .gitignore files:
SESSION.md
hint: Use -f if you really want to add them.
hint: Turn this message off by running
hint: "git config advice.addIgnoredFile false")
