# Code review — sla-budgets-1 / стадия impl, цикл 3 (закрытие хвостов ПМ: задачи 1.2 / 2.1)

Commit: 386c7752968c7569c6d74f1cbc317f91a2175b49

- **Проверяемый коммит:** 386c7752968c7569c6d74f1cbc317f91a2175b49 (HEAD worktree pipeline-sla-budgets-1-90a9d05a)
- **Ревьюер:** pi:code-reviewer (review-code, Флоу 4)
- **Арбитры:** openspec/changes/sla-budgets-1/{design.md (D1–D9), requirements.md r1, specs/{artifacts,deterministic-flow}/spec.md}, PLAN-sla-budgets-1.md
- **Скоп:** дельта после approve review-002 (2b7eabd..386c775) в части стадии impl и ее хвостов:
  impl-цикл 3 (`386c775` — tasks.md +16, примечания append-only), ПМ-размещение эскалаций
  review-002 (`bc78d7e` — `templates/sla.budgets.template.json` новый, `docs/CHANGELOG-gates.md` +1),
  ПМ-правка теста (`fbafc6d` — `tests/unit/test_sla_factory_init.py`, стаб openspec для CI),
  переименование review-файлов + `review-mapping.json` (J10, зона ПМ), arch-review
  (`d5f6248` — строка `SLA:` в `review-002-architecture.md`). Задачи 1.1/1.3/2.1/3.1 в кодовой
  части отревьюированы в review-001/002 и не изменялись с тех пор (проверено диффом:
  `scripts/**` в дельте пуст).

## Вердикт: Одобрить

Обе эскалации review-002, оставлявшие задачи 1.2 и 2.1 открытыми, закрыты проверяемо. Шаблон
1.2 размещен ПМом дословно равным верифицированному черновику dev (`diff` пуст — проверено
живым сравнением), валидатор на нем дает ровно 3 проблемы «target не задан» и ничего иного,
матрица D2/M-3 соблюдена, чисел SLA нет (target=null везде; `timeout_s`/`consecutive_failures`
— конфиг проб/алертов, не бюджеты, D1). Три skipif-теста снялись автоматически и зеленые
(задача 3.1 — полный сценарий `--with-sla` и re-run M-4 теперь выполняются, а не пропускаются).
CHANGELOG 2.1 несет все три кода SLA_*. Правка теста ПМом (`fbafc6d`) — graceful-стаб openspec
для CI по канону TC-J52-034: ни одно утверждение не ослаблено, у assert-семантики (exit-коды,
равенство шаблона, запрет перезаписи) поведение не изменилось — подтверждено зеленой активацией
тестов локально. Примечания цикла 3 в tasks.md — append-only (удалений нет). Регресс
полный: tests/unit 1596 passed / 0 failed, flow_check OK, openspec --strict 6/6 — все
прогоны этого же цикла ревью. Открытых blocker/major нет; два minor — косметика (см. таблицу).
Для J10-чекбоксов 1.2/2.1 требуется попадание этого ревью в review-mapping.json — зона ПМ
(эскалация ниже), на вердикт не влияет.

## Закрытие эскалаций review-002

| # | Эскалация | Статус | Факт проверки (этот цикл) |
|---|-----------|--------|---------------------------|
| 1 | Задача 1.2: разместить шаблон из черновика дословно | **Закрыт** | `templates/sla.budgets.template.json` существует; `diff templates/sla.budgets.template.json feature/sla-budgets-1/sla.budgets.template.draft.json` → пусто (дословное равенство, как требовала эскалация). Живой прогон `python3 scripts/sla_budgets.py templates/sla.budgets.template.json` → rc=1, **ровно 3 проблемы**, все «target не задан — никаких дефолтных чисел (FR-3)», иных нет (strict-ключи и матрица чисты). `test_template_loads_and_fails_validation` PASSED (требует: все проблемы — только target, FR-4/D3). Матрица D2/M-3: availability→probe, latency_p99_ms→probe (tier=probe допустим latency), backup_rpo_h→drill — нарушений нет. |
| 2 | Задача 2.1: строка кодов SLA_* в CHANGELOG-gates | **Закрыт** | `docs/CHANGELOG-gates.md:159` — все три кода `SLA_BUDGETS_INVALID / SLA_SECTION_MISSING / SLA_REVIEW_MISSING` с привязкой к flow_check и схеме. Критерий задачи «коды — в docs/CHANGELOG-gates.md» выполнен; сканер J65 на SLA-коды не реагирует (flow_check . = OK живым прогоном). |
| 3 | Задача 6.1: строка `SLA:` в arch-review (R6 dogfood) | **Закрыт** | `test-model/reviews/sla-budgets-1/review-002-architecture.md:8` — `SLA: n/a — SLA-условие не активно…` (fallback D7/I3 назван корректно: фабрика не несет ops/sla/budgets.json). Гейт SLA_REVIEW_MISSING на этом значении молчит по D6 (n/a — допустимое значение regex). |

Правка `tests/unit/test_sla_factory_init.py` (ПМ, fbafc6d) — отдельная проверка оси «чужие
тесты»: стаб `openspec` (`echo 2.1.0`, chmod 755, каталог под tmp_path каждого теста) кладется
в PATH для subprocess factory_init. Единственное использование openspec в factory_init —
информационная env-проверка `--version` (scripts/factory_init.py:767); ни один assert теста
не завязан на реальный вывод CLI, а путь «CLI отсутствует → WARNING» покрыт отдельным
TC-J52-034 (test_gate_harness). Ослабления нет: оба formerly-skipif теста теперь выполняются
и проходят локально (см. прогоны), `env=env` не мутирует глобальное окружение, стаб —
фиксированный литерал без инъекций. Аналог канона подтвержден (grep TC-J52-034).

## Замечания цикла 3

| # | Уровень | Файл/строка | Замечание | Рекомендация |
|---|---------|-------------|-----------|--------------|
| 1 | minor | docs/CHANGELOG-gates.md:159 | Строка кодов SLA_* оформлена list-пунктом `- sla-budgets-1: …` сразу после таблицы кодов (остальные коды — строки таблицы `\| CODE \| описание \|`). Читаемо, критерий задачи 2.1 выполнен, machine-гейт не задет — отклонение чисто стилистическое. | Нормализовать до строки таблицы можно в следующем касании файла (док-волна 4.1/архивация); самостоятельного действия не требует, не блокирует. |
| 2 | minor | tests/unit/test_sla_factory_init.py:20–22 | Модульный docstring в абзаце о шаблоне описывает состояние «до размещения ПМом» («лежит вне зоны dev… активируется, когда ПМ положит файл») — механизм skipif-автоактивации описан верно, но контекст устарел: файл размещен, тесты активны. | Обновить абзац при следующем касании файла (сопутствующая правка к актуальному состоянию); поведение не затрагивает. |

Blocker/major — нет.

## Проверенные Scenario (свежие прогоны в этом же цикле ревью)

- **Задача 1.2 / FR-4 / D3 (шаблон незаполненный):** шаблон — валидный JSON структуры
  `sla-budgets/1` с `target: null` во всех трех бюджетах; валидатор возвращает ровно 3
  проблемы «target не задан», иных проблем нет (живой прогон + тест). Примеры бюджета
  соблюдают матрицу D2 (tier=probe только availability/latency — M-3). Пояснений служебными
  ключами в JSON нет (strict чист) — задача 1.2 требует их в гайде 4.1 (вне этого диффа).
- **Задача 3.1 / D3 / M-4 (полный сценарий --with-sla):**
  `test_with_sla_installs_skeleton` PASSED — budgets.json побайтово равен шаблону,
  валидатор/prober установлены, post-init flow_check красен на незаполненном шаблоне
  (exit 1, `SLA_BUDGETS_INVALID` в stdout) — механизм гарантии «SLA учтен» работает;
  `test_rerun_keeps_customer_numbers_updates_scripts` PASSED — re-run `--with-sla --force`
  не затирает числа Заказчика (`НЕ перезаписан` в stdout), drift-правка копии скрипта
  откатывается кодом фабрики.
- **Регресс (полный сьют, не смоки):** `pytest tests/unit -q` → **1596 passed, 0 failed**
  (заявление dev цикла 3 подтверждено); SLA-набор из 4 файлов → **91 passed, 0 skipped**;
  явный прогон трех formerly-skipif тестов → 3 passed (см. выше).
- **Машинные ворота:** `python3 scripts/flow_check.py .` → **OK** (rc=0); `openspec validate
  --all --strict` → **6 passed, 0 failed**; `time.sleep(` в дельте нет; `shell=True|eval|exec|
  os.system|pickle` — чисто (subprocess — argv-списки); docstring'и unit-тестов без TC-ID —
  корректно (раскладка J66, помечено в шапках); маркеры [ops]/[design] во втором слоте
  tasks.md — типы задач [code][tests]/[docs], неприменимы.
- **Append-only:** tasks.md в коммите цикла 3 — только добавления (16 строк, удалений нет);
  review-файлы 001/002 — переименованы ПМом (format J10) с 1 добавленной строкой
  (Reviewer-Delegation штамп раннера — его строка, не копия); `docs/CHANGELOG-gates.md`,
  шаблон — новые строки только.
- **Зона диффа:** scripts/** и feature/** в дельте 2b7eabd..386c775 пусты — код задач
  1.1/1.3/2.1/3.1 не менялся после approve review-002 (возврата STALE-риска нет); правки —
  tasks.md (зона примечаний), templates/ (ПМ по эскалации), tests/unit (ПМ, инфраструктурный
  стаб CI), docs/ (ПМ), code-reviews/** (ПМ), test-model/reviews/** (архитектор).

## Что не проверено

- Задачи 4.1/4.2/5.1/6.1 (гайд sla-budgets.md, factory-map.html, калибровка на клонах реальных
  репо, полный `ci_local.py`, arch-review строки «SLA: проверено» на продуктовых пакетах,
  архивация) — вне диффа стадии impl, в этом ревью не проверялись.
- Поведение report prober'а при availability-бюджете и нуле успешных проб — ветка не менялась
  с review-002 (unchanged), отдельно не воспроизводилась; покрытие в тестах цикла 1.
- `ci_local.py` полный прогон (~10 мин, клон depth 1) — не запускался (задача 5.1, зона ПМ/дальнейших стадий).
- SESSION.md (модифицирован) и AGENTS.pi.md (untracked) — служебные файлы сессии, вне ревью.

## Эскалация ПМ (без изменения вердикта)

1. **J10-маппинг:** добавить в `code-reviews/sla-budgets-1/review-mapping.json` строку
   `"review-003-impl.md": ["1.2", "2.1"]` (зона code-reviews/** — не моя; чекбоксы 1.2/2.1
   в tasks.md отметить после приемки, как сделано для 1.1/1.3/3.1 в bc78d7e).
2. Дальше по манифесту: pm-accept → задачи 4.1/4.2 (док-волна), 5.1 (калибровка/регресс),
   6.1 (архивация; для продуктовых пакетов arch-review с `SLA:`-строкой — гейт R6).

Reviewer-Delegation: deleg-ed045676a95c40b6
