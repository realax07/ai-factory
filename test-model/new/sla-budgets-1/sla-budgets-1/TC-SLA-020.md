# TC-SLA-020 — Блок SLA без ID затронутых бюджетов

- **Change:** sla-budgets-1
- Requirement: Ворота SLA_SECTION_MISSING (FR-7)
- Scenario: Блок SLA без ID затронутых бюджетов
- **Трассировка:** FR-7, NFR-2 — openspec/changes/sla-budgets-1/specs/deterministic-flow/spec.md
- **Тип:** негативный
- **Приоритет:** Must

## Предусловия

- Клон фабрики ai-factory (`scripts/flow_check.py`), Python 3.11+.
- Fixture-репозиторий из раздела «Тестовые данные» создан в `$T/repo` (valid budgets.json с сервисом `api` и бюджетами `api/availability`, `api/latency_p99_ms`; в design.md блок `## SLA` есть, но бюджет `api/latency_p99_ms` в нем не трассирован).

## Шаги

1. Подготовить fixture-репозиторий: выполнить скрипт подготовки из раздела «Тестовые данные».
2. Из корня клона фабрики выполнить:
   `python3 scripts/flow_check.py "$T/repo" > "$T/fc.out" 2>&1; echo "exit=$?"; grep -c "SLA_SECTION_MISSING" "$T/fc.out"`.
3. Убедиться, что строка ошибки называет именно пропущенный бюджет: подстрока `нет трассировки бюджета api/latency_p99_ms`.
4. Повторить шаг 2 и сравнить вывод (NFR-3).

## Ожидаемый результат

- Шаг 2: `exit=1` (FLOW-ERROR), счетчик `SLA_SECTION_MISSING` >= 1.
- Шаг 3: строка вида `SLA_SECTION_MISSING: openspec/changes/sla-demo: нет трассировки бюджета api/latency_p99_ms в блоке ## SLA (формат: - <service_id>/<metric> — соблюдается | конфликт | не применим)` —
  нет ID затронутого бюджета.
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
printf '# Дизайн\n\n## SLA\n\n- api/availability — соблюдается\n' > "$P/design.md"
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
