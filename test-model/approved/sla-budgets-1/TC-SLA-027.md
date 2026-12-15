# TC-SLA-027 — Поздний return отменяет старую строку SLA

- **Change:** sla-budgets-1
- Requirement: Ворота SLA_REVIEW_MISSING (FR-8)
- Scenario: Поздний return отменяет старую строку SLA
- **Трассировка:** FR-8, NFR-2 — openspec/changes/sla-budgets-1/specs/deterministic-flow/spec.md
- **Тип:** негативный (актуальная итерация)
- **Приоритет:** Must

## Предусловия

- Клон фабрики ai-factory (`scripts/flow_check.py`), Python 3.11+.
- Fixture-репозиторий из раздела «Тестовые данные» создан в `$T/repo`: пакет в SLA-условии; review-001 содержит `SLA: проверено`, review-002 (актуальная итерация, максимальный NNN) — без строки `SLA:`.

## Шаги

1. Подготовить fixture-репозиторий: выполнить скрипт подготовки из раздела «Тестовые данные» (два файла ревью).
2. Из корня клона фабрики выполнить:
   `python3 scripts/flow_check.py "$T/repo" > "$T/fc.out" 2>&1; echo "exit=$?"; grep -c "SLA_REVIEW_MISSING" "$T/fc.out"`.
3. Убедиться, что ошибка указывает именно на актуальную итерацию: подстрока `review-002-architecture.md`.
4. Повторить шаг 2 и сравнить вывод (NFR-3).

## Ожидаемый результат

- Шаг 2: `exit=1` (FLOW-ERROR), счетчик `SLA_REVIEW_MISSING` >= 1 — старая строка `SLA: проверено` в review-001 ворота НЕ закрывает.
- Шаг 3: строка вида
  `SLA_REVIEW_MISSING: openspec/changes/sla-demo: в test-model/reviews/sla-demo/review-002-architecture.md (актуальная итерация) нет строки SLA: проверено | n/a | конфликт — <решение>` — фиксируется FLOW-ERROR по review-002.
- Шаг 4: вывод идентичен шагу 2.

## Тестовые данные

```bash
T=$(mktemp -d)
R="$T/repo"; P="$R/openspec/changes/sla-demo"
mkdir -p "$P" "$R/ops/sla" "$R/test-model/reviews/sla-demo"
printf '# ТЗ\n\n- R1: что-то\n' > "$P/requirements.md"
printf '# Предложение\n' > "$P/proposal.md"
printf -- '- [ ] 1.1 [code][tests] задача\n' > "$P/tasks.md"
printf '# SDD\n' > "$P/sdd.md"
printf 'Затрагивает api: обработчик запросов.\n' > "$P/impact.md"
printf '# Дизайн\n\n## SLA\n\n- api/availability — соблюдается\n- api/latency_p99_ms — соблюдается\n' > "$P/design.md"
cat > "$R/test-model/reviews/sla-demo/review-001-architecture.md" <<'EOF'
# Архитектурное ревью

## Вердикт: вернуть

SLA: проверено
EOF
cat > "$R/test-model/reviews/sla-demo/review-002-architecture.md" <<'EOF'
# Архитектурное ревью

## Вердикт: approve

Замечаний нет.
EOF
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
Примечание: актуальная итерация — максимальный NNN (review-002 > review-001); строки `SLA:` в ней нет.
