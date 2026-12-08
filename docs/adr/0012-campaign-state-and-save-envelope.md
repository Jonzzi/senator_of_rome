# ADR-0012: Состояние кампании и конверт JSON-сейва

- **Статус:** принято
- **Дата:** 2026-12-08
- **Связано:** `AGENTS.md`, `docs/architecture.md` (разделы 5, 16, 17, 21, 22), ADR-0002, ADR-0003, ADR-0004, ADR-0005, ADR-0011

## Контекст

Первый инкремент кампании требует сквозного каркаса: загрузка контента, создание
новой кампании, корень сохраняемого состояния, JSON-сейв, загрузка с тем же
`state_hash`, минимальный `PlayerView` без доступа к объективной истине и
headless-проверка. Домены (политика, экономика, война, семена, династия) пока
представлены срезами состояния с реальными интерфейсами, но без механик.

Нужно зафиксировать:

- что именно является корнем состояния и что в него не попадает;
- как `application` получает контент, не импортируя `content`;
- формат конверта сейва, расположение файлов и правила совместимости;
- как выглядит технический игрок до появления персонажей.

## Решение

### Корень состояния

- `CampaignState` — единственный сохраняемый корень. В инкременте 1 он содержит
  `meta`, `tick`, `turn`, `rng_streams`, `world`, `dynasty`, `information`,
  `obligations`, `chronicle`.
- Статический контент (карта, календарь, balance, локализация) в состояние не
  дублируется. Срезы будущих доменов добавляются в `CampaignState` по мере
  появления реального кода, а не заранее.
- Все игровые величины — целые; деньги — денарии, вероятности — basis points.
  `core/serialization.py` запрещает float и неупорядоченные множества.
- `state_hash = sha256(canonical_json(CampaignState))`, строка `sha256:<hex>`.
  `meta` входит в hash; конверт (`format`, версии, `saved_at`, `game_version`,
  сам hash) — нет.
- `campaign_id` детерминированно выводится из `campaign_seed`, `scenario_id` и
  `content_version` через BLAKE2b. Один seed + один контент = одна идентичность.

### Границы слоёв

- `application/ports/content.py` объявляет `ContentPort` и DTO `CalendarInfo`,
  `TurnRules`, `ScenarioStart`. `ContentRegistry` реализует порт структурно.
- `application/ports/saves.py` объявляет `SaveRepository`, `SaveSlot` и
  типизированные ошибки с ключами локализации.
- `application/game_session.py` — сессия: новый поход, загрузка слота, сборка
  `PlayerView`, hash, сохранение. Она не импортирует `content`, `infrastructure`
  или `pygame`.
- `application/campaign_factory.py` создаёт детерминированное начальное
  состояние; `application/view_assembler.py` собирает `PlayerView` только из
  знаний активного актора.
- `content/registry.py` и `infrastructure/persistence/` зависят от application;
  обратной зависимости нет.

### Технический игрок

- До этапа династии активный актор — `player` (`PlayerState.actor_id`), без gens
  и биографии, `life_stage` берётся из `balance.yaml` (`full`).
- На старте карта и контролёры считаются общими знаниями, поэтому
  `KnowledgeState` игрока содержит все 61 провинцию и стартовых контролёров.
  Это помечено `TODO(info)` и заменяется открытием знаний на этапе информации.
- `PlayerView` не читает `WorldState`: владельцы провинций приходят из
  `KnowledgeState`. UI получает только локализованные подписи, дату, ОД, фазу и
  `MapView`.

### Формат сейва

Файл — UTF-8 JSON с `indent=2` и сортировкой ключей. Конверт:

```json
{
  "format": "senator_of_rome.save",
  "schema_version": 1,
  "content_version": "0.1.0",
  "game_version": "0.1.0",
  "campaign_id": "campaign_<24 hex>",
  "campaign_seed": 42,
  "turn": 12,
  "date": {"historical_year": -300, "month": 7, "half": 0},
  "state_hash": "sha256:<64 hex>",
  "saved_at": "2026-12-08T12:00:00Z",
  "state": {"...": "CampaignState"}
}
```

- `state` — полный снимок. Зеркальные поля (`campaign_id`, `campaign_seed`,
  `turn`, `date`) проверяются при загрузке; несовпадение — повреждение.
- Загрузка проверяет Pydantic-схему конверта, версии, доменные инварианты,
  зеркала и пересчитанный `state_hash`.
- `saved_at` — системное время только в конверте, не в игре и не в hash.
- Журнал команд появится вместе с `CommandBus` (инкремент 2); сейчас его нет,
  потому что команд ещё нет. Формат конверта оставляет место для `journal`.

### Расположение и слоты

- По умолчанию: `%LOCALAPPDATA%\SenatorOfRome\saves`; переопределение —
  `SENATOR_OF_ROME_SAVE_DIR`. На других платформах — стандартная пользовательская
  директория данных.
- Слоты: `quicksave.json`, `autosave_0.json`..`autosave_2.json`,
  `manual_1.json`..`manual_99.json`.
- Autosave ротируется: сначала заполняются свободные слоты, затем заменяется
  слот с наименьшим `turn`. `load_latest_autosave` выбирает слот с наибольшим
  `turn`; при равенстве — с большим индексом.
- Запись атомарная: временный файл в той же директории, `fsync`, затем
  `os.replace`. Временные файлы не остаются после успеха или ошибки.
- MVP требует точного совпадения `content_version` и `schema_version`. Старые
  версии отклоняются с понятной ошибкой; цепочка миграций появится отдельным
  ADR до релиза. Сейвы из будущего не загружаются.

## Альтернативы

| Вариант | Почему нет |
|---|---|
| Хранить статический контент в `CampaignState` | раздувает сейв, дублирует источник истины, ломает миграции контента |
| Сериализовать доменные dataclasses через Pydantic `TypeAdapter` | на Python 3.11 требует `typing_extensions.TypedDict` и глубже связывает сейв со структурой домена |
| Один autosave-файл | теряется предыдущий ход при повреждении; нет отката на 2–3 хода |
| Путь `saves/<campaign_id>/<slot>.json` как в ADR-0004 | для MVP достаточно одного каталога; кампания уже различается по `campaign_id` в конверте, а каталоги усложняют выбор последнего autosave |
| Разрешать любой `content_version` при загрузке | скрытые висячие ID и несовместимые данные; нужна явная миграция |
| `pickle` или msgpack | пользователь выбрал JSON; `pickle` запрещён AGENTS |

## Последствия

**Плюсы:**

- сейв читается глазами, hash воспроизводим, загрузка проверяет целостность;
- application не знает о файлах и YAML;
- новый домен добавляется в `CampaignState` и `state_codec`, а не в UI;
- UI уже получает только `PlayerView`.

**Минусы:**

- ручной `state_codec` нужно обновлять при изменении доменных dataclasses;
- exact-version совместимость пока не даёт играть старые сейвы после правки
  контента;
- `_peek` autosave читает весь конверт ради `turn`; для MVP это допустимо,
  оптимизация — после профилирования;
- технический игрок и всезнающая карта — временные, до этапов династии и
  информации.

## Проверка

- `tests/content/test_content_config.py` — manifest, календарь, balance, порт.
- `tests/unit/test_campaign_factory.py` — детерминированный старт.
- `tests/unit/test_player_view.py` — view не читает `WorldState`.
- `tests/unit/test_state_codec.py` — roundtrip и ошибки декодирования.
- `tests/integration/test_save_roundtrip.py` — конверт, атомарность, autosave,
  hash mismatch, несовместимость версий.
- `tests/determinism/test_campaign_determinism.py` — одинаковый seed и save/load
  дают тот же hash.
- `tests/architecture/test_import_boundaries.py` — запрет импортов слоёв.
- `python -m senator_of_rome check` и `python tools/content_lint.py`.
