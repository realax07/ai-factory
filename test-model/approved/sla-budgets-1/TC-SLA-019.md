# TC-SLA-019 — Затронутый сервис без блока SLA

- **Change:** sla-budgets-1
- Requirement: Ворота SLA_SECTION_MISSING (FR-7)
- Scenario: Затронутый сервис без блока SLA
- **Трассировка:** FR-7, NFR-2 — openspec/changes/sla-budgets-1/specs/deterministic-flow/spec.md
- **Тип:** негативный
- **Приоритет:** Must

## Предусловия

- Клон фабрики ai-factory (`scripts/flow_check.py`), Python 3.11+.
- Fixture-репозиторий из раздела «Тестовые данные» создан в `$T/repo` (valid budgets.json с сервисом `api`; impact.md пакета упоминает `api`; в design.md блока `## SLA` нет).

## Шаги

1. Подготовить fixture-репозиторий: выполнить скрипт подготовки из раздела «Тестовые данные».
2. Из корня клона фабрики выполнить:
   `python3 scripts/flow_check.py "$T/repo" > "$T/fc.out" 2>&1; echo "exit=$?"; grep -c "SLA_SECTION_MISSING" "$T/fc.out"`.
3. Убедиться, что строка ошибки называет оба нетрассированных бюджета `api/availability` и `api/latency_p99_ms`.
4. Повторить шаг 2 и сравнить вывод (NFR-3).

## Ожидаемый результат

- Шаг 2: `exit=1` (FLOW-ERROR), счетчик `SLA_SECTION_MISSING` >= 1.
- Шаг 3: строка вида `SLA_SECTION_MISSING: openspec/changes/sla-demo: нет блока ## SLA в design.md — не трассированы: api/availability, api/latency_p99_ms` —
  SLA-затрагивающий пакет без блока SLA не проходит ворота.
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
printf '# Дизайн\n\nБез SLA-блока.\n' > "$P/design.md"
cat > "$R/ops/sla/budgets.json" <<'JSON'
{
  "schema": "sla-budgets/1",
  "services": [
    {
      "id": "api",
      "probe": {"type": "http", "url": "https://api.example.invalid/health", "timeout_s": 2},
      "budgets": [
        {"metric": "availability", "target": {"percent": 99.9, "window_days": 30}, "tier": "probe"},
        {"metric": "latency_p99_ms", "target": {"ms": 300}, "tier": "probe"}
      ],
      "alerts": {"consecutive_failures": 3, "channel": "telegram:main"}
    }
  ]
}
JSON
```
