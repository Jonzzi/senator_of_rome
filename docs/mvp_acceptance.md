# Приёмка MVP — Итерация 3

> Дата: 2026-12-16. Область: первый играбельный цикл «письма → обязательства →
> действия → хроника → смена хода → сохранение».
>
> Автоматизированный сценарий: `tests/scenario/test_mvp_acceptance.py`.
> Канонический контент Волны 0, схема сейва 5, `content_version 0.2.0`.

---

## 1. Критерии приёмки

| № | Критерий | Проверка | Итог |
|---|---|---|---|
| 1 | Новая кампания открывает стол с пятью письмами | `test_mvp_acceptance_first_cycle_reaches_delayed_letters` | ✅ |
| 2 | `O` открывает «Дела» с карты и со стола; экран показывает обязательства и хронику | там же + `test_ui_smoke.py` | ✅ |
| 3 | Ответ на `senate_summons` создаёт обязательство `attend_senate` со сроком на 2-м тике | приёмочный тест; `test_obligations_flow.py` | ✅ |
| 4 | Выполнение обязательства списывает 1 ОД, закрывает его, создаёт факт и запись хроники | приёмочный тест; `test_obligation_commands.py` | ✅ |
| 5 | Действие в личной фазе даёт локализованный результат, тост и запись хроники | приёмочный тест; `test_information_commands.py` | ✅ |
| 6 | Отложенные письма приходят на 2-м, 3-м и 4-м ходу | приёмочный тест; `test_canonical_content.py` | ✅ |
| 7 | `F5`/`F9` сохраняют обязательства, свойства, репутацию и хронику; `state_hash` совпадает | `test_mvp_acceptance_quicksave_roundtrips_deeds_stats_and_chronicle` | ✅ |
| 8 | Свойства, должности, репутация и сословие видны словами без сырых чисел | `test_player_view.py`; UI smoke | ✅ |
| 9 | Все статические проверки и headless-прогоны зелёные | команды из раздела 3 | ✅ |

---

## 2. Ручной прогон в окне

Требования: Windows, Python 3.11, окно 1920×1080.

1. Запустить `python -m senator_of_rome`.
2. Выбрать «Новая кампания», род и персонажа. Откроется стол с пятью письмами.
3. Прочитать письма. Ответить на `senate_summons` вариантом «Прийти».
4. Нажать `O` — открыть «Дела». В открытых обязательствах появился «Прийти в
   Сенат»; нажать «Выполнить». Проверить, что обязательство перешло в закрытые,
   а в хронике появилась запись.
5. Вернуться на стол, нажать `Space` четыре раза до личной фазы, выполнить
   «Расспросить о слухах». Появится тост с результатом, в хронике — новая запись.
6. Нажимать `Enter` (конец хода). На 2-м ходу придёт письмо о деньгах провинции,
   на 3-м — политическая угроза, на 4-м — восстание рабов.
7. Нажать `F5`, сделать ещё ход, затем `F9`. Кампания вернётся к сохранённому
   ходу: обязательство, свойства, репутация и хроника на месте.
8. Открыть `F` — в карточке персонажа свойства и репутация показаны словами.

---

## 3. Автоматические проверки

```powershell
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m pytest tests\scenario\test_mvp_acceptance.py -q
.\.venv\Scripts\python.exe -m ruff check src tests
.\.venv\Scripts\python.exe -m ruff format --check src tests
.\.venv\Scripts\python.exe -m mypy src
.\.venv\Scripts\python.exe tools\content_lint.py
.\.venv\Scripts\python.exe -m senator_of_rome check --seed 42
.\.venv\Scripts\python.exe -m senator_of_rome.simlab check
```

Ожидаемый результат: pytest — 402 теста (400 прежних + 2 приёмочных),
`ruff`/`mypy` без ошибок, `content_lint` — версия 0.2.0, schema 5, 61 провинция,
9600 тиков, `check`/`simlab check` — save/load и стабильный hash.

---

## 4. Результат прогона

Дата: 2026-12-16. Windows, Python 3.11, `.venv`.

| Проверка | Результат |
|---|---|
| `pytest` | 402 passed |
| `ruff check src tests` | All checks passed |
| `ruff format --check src tests` | 172 files already formatted |
| `mypy src` | no issues in 117 source files |
| `content_lint` | version 0.2.0, schema 5, 61 province, 61 scenario rows, 9600 ticks |
| `check --seed 42` | save/load ok, hash `sha256:5364614b…` |
| `simlab check` | save/load ok |
| `simlab run --seed 42 --years 400 --policy idle` | завершён на tick 792, род угас |

---

## 5. Известные ограничения

- В каноническом ростере нет процедурных браков и рождений, поэтому
  `simlab run --seed 42 --years 400 --policy idle` завершается досрочно: род
  угасает на 792-м тике (267 г. до н.э.). Это ограничение контента/объёма MVP,
  а не сбой приёмки.
- Свойства и репутация пока отображаются, но не влияют на проверки действий.
- Женское наследование при агнатическом первенстве — только скелет.
- Экономика, законы, армия, движение по карте, семена и LLM вне MVP-приёмки.

---

# Приёмка этапа 4.1 — «Живая династия»

> Дата: 2026-12-18. Область: все 7 родов, стартовые и процедурные браки,
> рождения, взросление, главы родов и первый 400-летний прогон.
> Канонический контент Волны 0, схема сейва 6, `content_version 0.2.0`.
>
> Раздел выше — историческая приёмка Итерации 3; ограничение о
> процедурных браках и рождениях снято этапом 4.1.

---

## 1. Критерии приёмки

| № | Критерий | Проверка | Итог |
|---|---|---|---|
| 1 | Все 7 родов и 35 стартовых персонажей создаются в новой кампании; выбор рода не теряет остальные | `test_campaign_factory.py` | ✅ |
| 2 | Стартовые браки канона превращаются в `Marriage`: 7 записей `marriage_1`…`marriage_7`, `sequences["marriage"] = 7` | `test_campaign_factory.py` | ✅ |
| 3 | Браки, рождения, взросление и главы родов симулируются для всех родов | `test_demography.py`, `test_dynasty_marriage.py` | ✅ |
| 4 | Процедурные имена идут через `name_key`, `names.yaml` и `ru.yaml`; `validate_names` и `content_lint` проходят | `test_names_content.py` | ✅ |
| 5 | Смерть неактивного рода не создаёт фактов/писем и скрыта из хроники активного рода; вдова и новый глава корректны | `test_player_view.py` | ✅ |
| 6 | Схема 6: roundtrip, обязательные поля, миграция `5 → 6`, ошибки `spouse_id` и hash | `test_state_codec.py`, `test_marriage_save.py` | ✅ |
| 7 | `simlab run --policy dynasty` печатает метрики и детерминирован; 400-летний прогон seed 1 не угасает; калибровка seed 1…10 — 5/10 | `test_simlab.py`, прогоны ниже | ✅ |
| 8 | Все статические и headless-проверки зелёные | команды из раздела 3 | ✅ |

---

## 2. Что реализовано

- Кампания хранит все 7 родов и 35 стартовых персонажей; активный
  персонаж выбирается отдельно.
- `Marriage` как отдельная сущность с историей и статусами
  `active`/`widowed`; `spouse_id` — только текущий супруг; при браке
  жена переходит в род мужа с сохранением `natal_gens_id`; добавлен
  статус `widow` и строка супруга в карточке семьи.
- Демография в стадии `lifecycle` перед смертями: взросление, рождения,
  браки, `ensure_head_of_gens` для каждого рода. Стартовый тик —
  авторский снимок, ежегодные броски начинаются после него.
- Детерминированные stateless-потоки `RngService.derived` для
  демографических бросков; снимок RNG не растёт.
- `content/core/names.yaml`, `NamePool`, `validate_names`, `name_key`,
  локализация имён; плейсхолдеры помечены `TODO(content)`.
- Схема сейва 6 и миграция `5 → 6`; `content_version` остался `0.2.0`.
- `simlab run --policy idle|dynasty` с метриками `dynasty:` и
  `gens_extinct:`; цикл ходов и демография общие, `--policy` — метка
  целевого сценария.

Вне объёма 4.1: женское наследование и усыновление (этап 4.3),
беременность, здоровье/стресс, влияние черт на проверки, выбор игрока в
демографии и новые экраны.

---

## 3. Автоматические проверки

```powershell
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m ruff check src tests
.\.venv\Scripts\python.exe -m ruff format --check src tests
.\.venv\Scripts\python.exe -m mypy src
.\.venv\Scripts\python.exe tools\content_lint.py
.\.venv\Scripts\python.exe -m senator_of_rome check --seed 42
.\.venv\Scripts\python.exe -m senator_of_rome.simlab check
.\.venv\Scripts\python.exe -m senator_of_rome.simlab run --seed 1 --years 400 --policy dynasty
```

Ожидаемый результат: pytest — 531 тест, `ruff`/`mypy` без ошибок,
`content_lint` — версия 0.2.0, schema 6, 61 провинция, 61 строка
сценария, 9600 тиков; `check`/`simlab check` — save/load и стабильный
hash; 400-летний прогон seed 1 — `gens_extinct: no`.

---

## 4. Результат прогона

Дата: 2026-12-18. Windows, Python 3.11, `.venv`.

| Проверка | Результат |
|---|---|
| `pytest` | 531 passed |
| `ruff check src tests` | All checks passed |
| `ruff format --check src tests` | 178 files already formatted |
| `mypy src` | no issues in 119 source files |
| `content_lint` | version 0.2.0, schema 6, 61 provinces, 61 scenario rows, 9600 ticks |
| `check --seed 42` | save/load ok, hash `sha256:fe20518e…` |
| `simlab check` | save/load ok |
| `simlab run --seed 1 --years 400 --policy dynasty` | `finished: yes at tick 9599`, `7 gentes, 8 living, active_gens_living=8`, `gens_extinct: no`, 6878 команд, журнал 500 записей, ~157 с |
| `quicksave.json` после прогона seed 1 | 1 056 937 байт (~1,0 МБ), hash `sha256:566ebf4a…` |

Калибровка целевого сценария на каноническом контенте (400 лет):

| Набор seed | Выжило | Seed |
|---|---:|---|
| 1…10 | 5/10 | 1, 3, 5, 6, 8 |
| 0…9 | 5/10 | контрольный сдвиг |
| 11…20 | 2/10 | чувствительность к seed |

---

## 5. Известные ограничения этапа 4.1

- Женское наследование и усыновление не реализованы — этап 4.3.
- Беременность, здоровье/стресс, влияние черт на проверки и выбор
  игрока в демографии не входят в 4.1.
- Коэффициенты `dynasty.demography` — стартовая калибровка
  `TODO(balance)`: на seed 1…10 выживает 5/10, на 11…20 — 2/10.
- Процедурные имена в `content/core/names.yaml` и `ru.yaml` —
  плейсхолдеры `TODO(content)` до замены авторскими.
- 400-летний прогон занимает около 157 секунд, сейв — около 1,0 МБ;
  оптимизация не входила в этап.
- `--policy idle|dynasty` пока не меняет поведение симуляции, а только
  маркирует целевой сценарий и печатает метрики демографии.
- Экономика, законы кроме агнатического первенства, армия, движение по
  карте, семена и LLM вне этапа.

---

# Приёмка этапа A — LLM-слой (порт, шаблон, адаптер, кэш)

> Дата: 2026-12-19. Область: `NarrativePort`, `TemplateNarrator`,
> OpenAI-совместимый адаптер, конфиг `config/llm.yaml`, кэш вне сейва,
> circuit breaker и контрактные тесты (ADR-0025).
> Интеграция нарратива в стол писем и UI — этап B, диалоги NPC — этап C.

---

## 1. Критерии приёмки

| № | Критерий | Проверка | Итог |
|---|---|---|---|
| 1 | Контракт запроса/ответа, закрытые словари и валидация claims/disclosures/длины | `test_narrative_contract.py` | ✅ |
| 2 | `NarrativeService` всегда даёт шаблонный fallback с `source`/`degraded`/`error_code` | `test_narrative_service.py` | ✅ |
| 3 | Запрос письма содержит только воспринятые claims, карточку отправителя и локализованные подписи | `test_narrative_service.py` | ✅ |
| 4 | `config/llm.yaml` по умолчанию выключен, секреты только из env, `extra_body` не переопределяет протокольные поля | `test_narrative_config.py` | ✅ |
| 5 | Кэш LRU хранится вне сейва, переживает перезапуск и деградирует при повреждении | `test_narrative_cache.py` | ✅ |
| 6 | Строгая JSON-схема, кэш валидных ответов, ретраи, circuit breaker, `extra_body` клиента | `test_narrative_llm.py` | ✅ |
| 7 | Нарратив не меняет `CampaignState` и `state_hash` | `test_narrative_service.py`, ручной smoke | ✅ |
| 8 | Ручной smoke против локального `llama.cpp` (`127.0.0.1:1337/v1`) | сценарий ниже | ✅ |

---

## 2. Проверки

| Проверка | Результат |
|---|---|
| `pytest` | 568 passed |
| `ruff check src tests` | All checks passed |
| `ruff format --check src tests` | 194 files already formatted |
| `mypy src` | no issues in 130 source files |
| `content_lint` | version 0.2.0, schema 6, 61 province, 61 scenario rows, 9600 ticks |
| `check --seed 42` | save/load ok, hash `sha256:fe20518e…` |
| `simlab check` | save/load ok |

Ручной smoke: `build_narrative_service()` с временным `enabled: true` и
временным `cache_path` на письме `msg_000001` (`senate_summons`) вернул
`source=llm`, `degraded=False`, русский текст с валидным тоном и
`used_claim_ids=['claim_000001']`, `state_hash` не изменился. Повторный
вызов обслужен кэшем без обращения к провайдеру.

---

## 3. Что осталось

- Этап B: подключение `NarrativeService` к столу писем и UI,
  отображение источника/деградации без утечки объективной истины —
  реализован, см. приёмку этапа B ниже.
- Этап C: диалоги NPC по Book 6 §6.9 и валидируемое применение обещаний
  через доменные команды.
- Фоновый/асинхронный вызов провайдера, чтобы не блокировать поток UI на
  время таймаута — реализован в этапе B (`ThreadedNarrativeRunner`).

---

# Приёмка этапа B — LLM-слой в столе писем

> Дата: 2026-12-19. Область: фоновый пересказ письма на столе, DTO,
> `LetterNarrativeUseCase`, `ThreadedNarrativeRunner`, `--llm-config`,
> локализация и тесты (ADR-0026). Диалоги NPC — этап C.

## 1. Критерии приёмки

| № | Критерий | Проверка | Итог |
|---|---|---|---|
| 1 | LLM выключен/нет конфига — игра играется офлайн, элементы пересказа скрыты | `test_ui_narrative.py`, `test_narrative_desk.py`, `test_narrative_desk_composition.py` | ✅ |
| 2 | Явная кнопка запускает пересказ; оригинал письма остаётся каноническим; состояния loading/ready/degraded | `test_ui_narrative.py`, `test_narrative_desk.py` | ✅ |
| 3 | Запрос выполняется вне UI-потока, рендер не блокируется медленным провайдером | `test_narrative_worker.py`, `test_ui_narrative.py` | ✅ |
| 4 | Таймаут/ошибка/невалидный ответ/неизвестный код дают шаблон, локализованную причину и повтор для retryable; `missing_api_key` не повторяется | `test_narrative_desk.py`, `test_ui_narrative.py` | ✅ |
| 5 | Невалидный/явно отсутствующий конфиг показывает уведомление и не создаёт воркер; отсутствующий дефолтный конфиг молча выключает слой | `test_narrative_desk_composition.py`, `test_narrative_config.py` | ✅ |
| 6 | Пересказ не меняет `CampaignState` и `state_hash`, не попадает в сейв | `test_narrative_desk.py`, `test_ui_narrative.py` | ✅ |
| 7 | Смена кампании/персонажа/загрузка/выход в меню/закрытие сбрасывают экранное состояние и отменяют ожидающие задачи | `test_narrative_desk.py`, `test_ui_narrative.py` | ✅ |
| 8 | Детали письма прокручиваются, ответы закреплены, клики и колесо мыши согласованы; строки локализованы | `test_ui_narrative.py`, `test_ui_localization.py` | ✅ |

## 2. Проверки

| Проверка | Результат |
|---|---|
| `pytest` | 619 passed |
| `ruff check src tests` | All checks passed |
| `ruff format --check src tests` | 202 files already formatted |
| `mypy src` | no issues in 134 source files |
| `content_lint` | version 0.2.0, schema 6, 61 province, 61 scenario rows, 9600 ticks |
| `check --seed 42` | save/load ok, hash `sha256:fe20518e…` |
| `simlab check` | save/load ok |

Проверка этапа B выполнена с фейковыми нарраторами и реальным
`ThreadedNarrativeRunner`; живой smoke против локального `llama.cpp` в этом
этапе не повторялся (адаптер этапа A остаётся без изменений, провайдер
опционален).

## 3. Что осталось

- Этап C: диалоги NPC по Book 6 §6.9 и валидируемое применение
  `promises`/`disclosures` через доменные команды.
- Streaming и пересказ в архиве/семье не входили в этап B.
