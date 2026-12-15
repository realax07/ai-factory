# TC-SLA-028 — Чужая schema при непустом services — FLOW-ERROR SLA_BUDGETS_INVALID

- **Change:** sla-budgets-1
- Requirement: Ворота SLA_BUDGETS_INVALID (FR-6, FR-9)
- **Трассировка:** FR-6, FR-9, NFR-2, NFR-3 — openspec/changes/sla-budgets-1/specs/deterministic-flow/spec.md.
  Трассировка на Requirement (сценария в спеке нет): MUST-ветка текста требования —
  «любое несоответствие (битый JSON, **чужая schema**, …) MUST давать FLOW-ERROR
  SLA_BUDGETS_INVALID»; fallback I3 молчит только при пустых/отсутствующих `services`
  (см. контрольную пару TC-SLA-018 — те же данные при пустом services). Пробел сценария
  спеки зафиксирован review-003 (дефекты спеки, п. 1) — эскалирован ПМ; ветка остается
  на уровне текста требования до решения ПМ.
- **Тип:** негативный
- **Приоритет:** Must

## Предусловия

- Клон фабрики ai-factory (`scripts/flow_check.py`, `scripts/sla_budgets.py`), Python 3.11+.
- Fixture-репозиторий из раздела «Тестовые данные» создан в `$T/repo` (активный пакет
  `sla-demo`; budgets.json существует, `schema` — чужая `other/9`, `services` — НЕпустой:
  сервис `api` со схемно-валидным бюджетом `availability` tier=probe — чтобы триггером
  была только чужая schema, а не матрица/target).

## Шаги

1. Подготовить fixture-репозиторий: выполнить скрипт подготовки из раздела «Тестовые данные».
2. Из корня клона фабрики выполнить:
   `python3 scripts/flow_check.py "$T/repo" > "$T/fc.out" 2>&1; echo "exit=$?"; grep -c "SLA_BUDGETS_INVALID" "$T/fc.out"`.
3. Убедиться в изоляции гейта: всего строк `SLA_` в выводе — 1 (только SLA_BUDGETS_INVALID):
   design.md пакета содержит блок `## SLA` с трассировкой бюджетов затронутого сервиса,
   каталог reviews пуст — SLA_SECTION_MISSING и SLA_REVIEW_MISSING не срабатывают.
4. Повторить шаг 2 на неизменном репозитории и сравнить вывод (NFR-3).

## Ожидаемый результат

- Шаг 2: `exit=1` (FLOW-ERROR), счетчик `SLA_BUDGETS_INVALID` >= 1 — непустой `services`
  отключает fallback I3, валидация схемы выполняется и отвергает чужую schema.
- Шаг 2: строка вида
  `SLA_BUDGETS_INVALID: ops/sla/budgets.json — root: schema 'other/9' — ожидалась 'sla-budgets/1'`.
- Шаг 3: счетчик `grep -c "SLA_" "$T/fc.out"` равен `1` — других SLA-ошибок нет.
- Шаг 4: вывод идентичен шагу 2.

## Тестовые данные

```bash
T=$(mktemp -d)
R="$T/repo"; P="$R/openspec/changes/sla-demo"
mkdir -p "$P" "$R/ops/sla"
printf '# ТЗ\n\n- R1: что-то\n' > "$P/requirements.md"
printf '# Предложение\n' > "$P/proposal.md"
printf -- '- [ ] 1.1 [code][tests] задача\n' > "$P/tasks.md"
printf '# SDD\n' > "$P/sdd.md"
printf 'Затрагивает api: обработчик запросов.\n' > "$P/impact.md"
printf '# Дизайн\n\n## SLA\n\n- api/availability — соблюдается\n- api/latency_p99_ms — соблюдается\n' > "$P/design.md"
cat > "$R/ops/sla/budgets.json" <<'JSON'
{
  "schema": "other/9",
  "services": [
    {
      "id": "api",
      "probe": {"type": "http", "url": "https://api.example.invalid/health", "timeout_s": 2},
      "budgets": [
        {"metric": "availability", "target": {"percent": 99.9, "window_days": 30}, "tier": "probe"}
      ],
      "alerts": {"consecutive_failures": 3, "channel": "telegram:main"}
    }
  ]
}
JSON
```
