# TC-SLA-013 — report сигналит при нарушении бюджета

- **Change:** sla-budgets-1
- Requirement: Prober: сбор проб и отчетность (FR-5)
- Scenario: report сигналит при нарушении бюджета
- **Трассировка:** FR-5 — openspec/changes/sla-budgets-1/specs/artifacts/spec.md
- **Тип:** негативный (сигнал нарушения) + граничный (alerts consecutive_failures)
- **Приоритет:** Must

## Предусловия

- Клон фабрики ai-factory (`scripts/sla_prober.py`), Python 3.11+.
- Фикстура из раздела «Тестовые данные»: budgets.json (availability tier=probe с target 95.0%, throughput tier=ci-smoke, alerts consecutive_failures=3), хранилище с 10 пробами за окно (9 успешных, 1 неуспешная).

## Шаги

1. Подготовить фикстуру: выполнить скрипт подготовки из раздела «Тестовые данные» (файлы budgets.json, seed_report.py, seed_alerts.py; хранилище засеяно).
2. Выполнить отчет: `python3 scripts/sla_prober.py report --budgets "$T/ops/sla/budgets.json" --store "$T/ops/sla/history.db" --window-days 7; echo "exit=$?"`.
3. Проверить отсутствие чужих вердиктов: `grep -c "throughput" "$T/report.out"` (после перенаправления stdout шага 2 в `$T/report.out`).
4. Вариант Б (ветвь consecutive_failures сценария): засеять 3 последние пробы подряд неуспешными `python3 "$T/seed_alerts.py" "$T/ops/sla/history.db"` и повторить шаг 2.

## Ожидаемый результат

- Шаг 2: `exit=1`; stdout содержит строку отчета вида
  `api: проб 10 за окно 7д, uptime 90.00%, p95 860ms, p99 892ms` (uptime % и p95/p99 по сервисам напечатаны)
  и вердикт вида `  api/availability: НАРУШЕНИЕ — uptime 90.00% < 95.0%` — бюджет tier=probe нарушен (uptime 90.00% ниже target 95.0%).
- Шаг 3: счетчик `0` — бюджетов прочих tier (throughput ci-smoke) в вердиктах нет.
- Шаг 4: `exit=1`; stdout содержит строку вида `  alerts api: НАРУШЕНИЕ — 3 последних проб подряд неуспешны` —
  consecutive_failures из alerts тоже сигналит.

## Тестовые данные

```bash
T=$(mktemp -d)
mkdir -p "$T/ops/sla"
cat > "$T/ops/sla/budgets.json" <<'JSON'
{
  "schema": "sla-budgets/1",
  "services": [
    {
      "id": "api",
      "probe": {"type": "http", "url": "https://api.example.invalid/health", "timeout_s": 2},
      "budgets": [
        {"metric": "availability", "target": {"percent": 95.0, "window_days": 7}, "tier": "probe"},
        {"metric": "throughput", "target": {"rps": 100}, "tier": "ci-smoke"}
      ],
      "alerts": {"consecutive_failures": 3, "channel": "telegram:main"}
    }
  ]
}
JSON
cat > "$T/seed_report.py" <<'PY'
import sqlite3, sys, time
c = sqlite3.connect(sys.argv[1])
c.execute("CREATE TABLE IF NOT EXISTS probes (ts INTEGER, service TEXT, ok INTEGER, latency_ms INTEGER)")
now = int(time.time())
rows = [(now - 3600, "api", 1, 100 * (i + 1)) for i in range(9)]  # 9 успешных, латентность 100..900
rows.append((now - 1800, "api", 0, 0))                            # 1 неуспешная
c.executemany("INSERT INTO probes VALUES (?,?,?,?)", rows)
c.commit(); c.close()
PY
cat > "$T/seed_alerts.py" <<'PY'
import sqlite3, sys, time
c = sqlite3.connect(sys.argv[1])
now = int(time.time())
rows = [(now - 60 * i, "api", 0, 0) for i in range(3)]  # 3 последние подряд неуспешные
c.executemany("INSERT INTO probes VALUES (?,?,?,?)", rows)
c.commit(); c.close()
PY
python3 "$T/seed_report.py" "$T/ops/sla/history.db"
```
Примечание: p95=860ms и p99=892ms — линейная интерполяция по 9 успешным пробам 100..900ms; в report попадают только успешные пробы (латентность неуспешной — время до ошибки).
