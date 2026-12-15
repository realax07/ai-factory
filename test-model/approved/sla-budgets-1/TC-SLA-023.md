# TC-SLA-023 — Нет пересечения сервисов

- **Change:** sla-budgets-1
- Requirement: Ворота SLA_SECTION_MISSING (FR-7)
- Scenario: Нет пересечения сервисов
- **Трассировка:** FR-7, NFR-2 — openspec/changes/sla-budgets-1/specs/deterministic-flow/spec.md
- **Тип:** негативный (no-op / калибровка ложных срабатываний)
- **Приоритет:** Must

## Предусловия

- Клон фабрики ai-factory (`scripts/flow_check.py`), Python 3.11+.
- Fixture-репозиторий из раздела «Тестовые данные» создан в `$T/repo` (valid budgets.json с сервисом `api`; impact.md пакета НЕ упоминает ни один id сервисов budgets.json).

## Шаги

1. Подготовить fixture-репозиторий: выполнить скрипт подготовки из раздела «Тестовые данные».
2. Из корня клона фабрики выполнить:
   `python3 scripts/flow_check.py "$T/repo" > "$T/fc.out" 2>&1; echo "exit=$?"; grep -c "SLA_" "$T/fc.out"`.
3. Повторить шаг 2 и сравнить вывод (NFR-3).

## Ожидаемый результат

- Шаг 2: `exit=0`; счетчик `SLA_` равен `0` — проверка no-op, ошибки нет (impact.md не упоминает сервис `api` из budgets.json).
- Шаг 3: вывод идентичен шагу 2.

## Тестовые данные

```bash
T=$(mktemp -d)
R="$T/repo"; P="$R/openspec/changes/sla-demo"
mkdir -p "$P" "$R/ops/sla"
printf '# ТЗ\n\n- R1: что-то\n' > "$P/requirements.md"
printf '# Предложение\n' > "$P/proposal.md"
printf -- '- [ ] 1.1 [code][tests] задача\n' > "$P/tasks.md"
printf '# SDD\n' > "$P/sdd.md"
printf 'Затрагивает storage: индексы и миграции.\n' > "$P/impact.md"
printf '# Дизайн\n' > "$P/design.md"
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
Примечание: сервисы budgets.json (`api`) и слова impact.md (`storage`) не пересекаются; блок `## SLA` в design.md не нужен — гейт до него не доходит.
