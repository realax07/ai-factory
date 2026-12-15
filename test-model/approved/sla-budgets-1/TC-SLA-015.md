# TC-SLA-015 — Битый tier в budgets.json

- **Change:** sla-budgets-1
- Requirement: Ворота SLA_BUDGETS_INVALID (FR-6, FR-9)
- Scenario: Битый tier в budgets.json
- **Трассировка:** FR-6, NFR-2, NFR-3 — openspec/changes/sla-budgets-1/specs/deterministic-flow/spec.md
- **Тип:** негативный
- **Приоритет:** Must

## Предусловия

- Клон фабрики ai-factory (`scripts/flow_check.py`, `scripts/sla_budgets.py`), Python 3.11+.
- Fixture-репозиторий из раздела «Тестовые данные» создан в `$T/repo` (активный пакет `sla-demo`, budgets.json с tier `measurement` вне перечня пяти: probe | ci-smoke | drill | loadtest | declared).

## Шаги

1. Подготовить fixture-репозиторий: выполнить скрипт подготовки из раздела «Тестовые данные».
2. Из корня клона фабрики выполнить:
   `python3 scripts/flow_check.py "$T/repo" > "$T/fc.out" 2>&1; echo "exit=$?"; grep -c "SLA_BUDGETS_INVALID" "$T/fc.out"`.
3. Убедиться, что строка ошибки содержит текст проблемы валидатора (подстрока `вне перечня` с перечнем пяти tier).
4. Повторить шаг 2 на неизменном репозитории и сравнить вывод (NFR-3).

## Ожидаемый результат

- Шаг 2: `exit=1` (FLOW-ERROR), счетчик `SLA_BUDGETS_INVALID` >= 1.
- Шаг 3: строка вида `SLA_BUDGETS_INVALID: ops/sla/budgets.json — services[0].budgets[0]: tier 'measurement' вне перечня probe, ci-smoke, drill, loadtest, declared (FR-2)` — фиксируется FLOW-ERROR с текстом проблемы.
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
  "schema": "sla-budgets/1",
  "services": [
    {
      "id": "api",
      "probe": {"type": "http", "url": "https://api.example.invalid/health", "timeout_s": 2},
      "budgets": [
        {"metric": "availability", "target": {"percent": 99.9, "window_days": 30}, "tier": "measurement"}
      ],
      "alerts": {"consecutive_failures": 3, "channel": "telegram:main"}
    }
  ]
}
JSON
```
