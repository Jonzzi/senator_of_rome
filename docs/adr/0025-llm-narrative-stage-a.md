# ADR-0025: Этап A LLM-слоя: порт, шаблон, адаптер и кэш

- **Статус:** принято
- **Дата:** 2026-12-19
- **Связано:** `AGENTS.md` (разделы 3.1, 3.2, 3.6, 3.7, 10, 11, 12),
  `docs/architecture.md` (раздел 19), `docs/book_06_info.md`,
  `docs/book_13_models.md`, ADR-0002, ADR-0004, ADR-0008
- **Уточняет:** ADR-0008 в части формата конфига, кэша, circuit breaker,
  валидации ответа и необязательных полей запроса провайдера
- **Заменяет:** отсутствует

## Контекст

ADR-0008 задаёт границы LLM-слоя, но не фиксирует исполнимый контракт.
Для этапа A нужно реализовать опциональный нарративный слой так, чтобы:

- игра полностью работала без LLM и без сети;
- запрос содержал только уже воспринятые игроком/NPCclaims и
  локализованный контекст, без объективной истины (`Fact`, `truth`,
  `secrecy`, `subjects`, `WorldState`);
- невалидный, медленный или недоступный провайдер не ломал ход и
  детерминированно давал шаблонный текст;
- кэш не попадал в сейв и `state_hash`;
- локальная reasoning-модель (Gemma 4 через llama.cpp) могла отключить
  размышления провайдерским полем запроса без добавления зависимостей.

Этап A охватывает только порт, сервис, конфиг, шаблоны и
OpenAI-совместимый адаптер. Интеграция в письма и UI — этап B, диалоги
NPC — этап C.

## Решение

### Контракт и сервис

- Порт и DTO находятся в
  `src/senator_of_rome/application/ports/narrative.py`:
  `NarrativeRequest`, `NarrativeResponse`, `NarrativeClaim`,
  `NarrativeNpcCard`, `NarrativeConstraints`, `NarrativePort`,
  `NarrativeCache`. Версия схемы — `NARRATIVE_SCHEMA_VERSION = 1`.
- Закрытые словари: `NarrativeScene` (`letter`, `dialogue`),
  `NarrativeTone`, `NarrativePromise`, `NarrativeSource`
  (`template`, `llm`).
- `NarrativeRequest.validate_response()` проверяет длину текста,
  `used_claim_ids ⊆ allowed_claim_ids` и
  `disclosures ⊆ allowed_disclosures`; нарушение даёт
  `NarrativeValidationError` с кодом `invalid_response`.
- `NarrativeService` в
  `src/senator_of_rome/application/narrative_service.py` всегда имеет
  шаблонный fallback. На любую ошибку провайдера, включая неожиданное
  исключение, возвращается `NarrativeResult(source=template,
  degraded=True, error_code=...)` с текстом `TemplateNarrator`.
- `build_letter_narrative_request()` принимает только доставленные
  письма активного персонажа (`queued`, `read`, `answered`), берёт
  воспринятый текст claims через `perception.render_claim_text`, имя
  отправителя из локализации, названия категории/канала и не копирует
  факты, тайны и мировые значения. Функция не мутирует
  `CampaignState`; `state_hash` до и после нарратива совпадает.

### Конфиг и секреты

- `config/llm.yaml` (схема `format: 1`) по умолчанию содержит
  `enabled: false`, провайдер `openai_compatible`,
  `base_url: http://127.0.0.1:1337/v1`,
  `model: AtomicChat/gemma-4-E4B-it-Q4_K_M`, `timeout: 20.0`,
  `max_retries: 1`, `temperature: 0.2`, `max_tokens: 320`,
  `circuit_breaker: {failure_threshold: 3, cooldown_seconds: 60}`,
  `cache: {enabled: true, path: null, max_entries: 256}`.
- Секреты в YAML не хранятся. `api_key_env` — только имя переменной
  окружения; ключ читает `resolve_api_key()`. `.env.example` содержит
  пустой шаблон, `.env` в `.gitignore`.
- `extra_body` — необязательный словарь провайдерских полей запроса,
  передаваемых как есть. Закрытый список зарезервированных полей
  (`model`, `messages`, `stream`, `temperature`, `max_tokens`) запрещён
  и в конфиге, и в клиенте; значения обязаны быть JSON-сериализуемы.
- Для локального профиля Gemma 4 прописано
  `extra_body.chat_template_kwargs.enable_thinking: false`, иначе
  reasoning-модель возвращает пустой `content` и текст в
  `reasoning_content`.

### Адаптер, кэш и деградация

- `infrastructure/narrative/openai_compat.py` — клиент на stdlib
  `urllib.request` без новых зависимостей. Ответ ограничен 1 МБ,
  запрос и ответ — UTF-8 JSON. Ретраятся только `provider_timeout`,
  `provider_unavailable`, HTTP 429 и 5xx; прочие ошибки не ретраятся.
- `infrastructure/narrative/schema.py` — строгая Pydantic-схема
  `extra="forbid"`: только `text`, `tone`, `used_claim_ids`,
  `disclosures`, `promises`. Допускается один внешний JSON-fence
  ```json ... ```; любой другой свободный текст отклоняется.
- `infrastructure/narrative/prompts.py` — system prompt отделён от
  пользовательских данных; запрос сериализуется как JSON-объект и
  помечен как недоверенные данные, что защищает от prompt injection.
- `infrastructure/narrative/llm_narrator.py`:
  - circuit breaker открывается после 3 ошибок подряд на 60 секунд;
  - попадание в кэш разрешено при открытом breaker;
  - валидный ответ кэшируется, невалидный — нет;
  - ключ кэша — `sha256` канонического JSON от
    `schema_version + provider + base_url + model + system + user`.
- `infrastructure/narrative/cache.py` — файловый LRU-кэш
  `narrative.json` в пользовательском каталоге кэша рядом с сейвами
  (`%LOCALAPPDATA%/SenatorOfRome/cache/narrative.json` на Windows), а
  также memory/null-реализации. Кэш не входит в сейв и `state_hash`.
  Повреждённый файл или ошибка I/O логируются и деградируют без
  падения игры. В кэше только валидированный текст и классификация, без
  промптов, тел claims и секретов.
- `TemplateNarrator` детерминирован и возвращает `fallback_text`.
  `UnavailableNarrator("missing_api_key")` даёт штатную деградацию,
  если конфиг требует ключ, а переменная окружения не задана.
- `build_narrative_service()` в `infrastructure/narrative/factory.py`
  собирает сервис без обращения к сети; при `enabled: false` создаётся
  только шаблонный сервис.

## Альтернативы

| Вариант | Почему нет |
|---|---|
| SDK провайдера (`openai`, `httpx`) | новая зависимость; stdlib `urllib` достаточно для одного POST |
| Кэш внутри JSON-сейва | раздувает сейв, ломает канонический `state_hash`, усложняет миграции |
| Разрешить любые поля ответа LLM | модель могла бы добавить числа, статусы или новые факты |
| Парсить свободный текст и искать JSON внутри | нарушает строгий контракт и маскирует невалидный ответ |
| Ретраить все ошибки | 4xx и нарушения схемы не лечатся повтором, растёт задержка хода |
| Отключение thinking через промпт | reasoning-модель всё равно тратит токены на `reasoning_content`; нужно поле шаблона провайдера |
| Хранить `extra_body` без ограничений | можно переопределить `messages`/`model` и сломать контракт запроса |

## Последствия

**Плюсы:**

- игра работает офлайн и с выключенным LLM;
- любой сбой провайдера даёт предсказуемый шаблон и код причины;
- знания игрока/NPC не расширяются за счёт LLM;
- кэш переживает перезапуск, но не влияет на детерминизм кампании;
- локальный провайдер можно включить правкой одного YAML-файла;
- новые зависимости не добавлены.

**Минусы и ограничения:**

- этап A не подключён к UI и столу писем: сервис и билдер запроса
  доступны только коду/тестам;
- кэш общий для пользователя и не привязан к кампании; при смене
  персонажа ключ меняется вместе с запросом;
- `extra_body` — доверенная настройка разработчика/пользователя, а не
  данные игры;
- синхронный вызов блокирует поток на время таймаута; асинхронный или
  фоновый вызов — отдельное решение;
- диалоги NPC и применение обещаний к миру остаются этапам B/C.

## Проверка

- `tests/unit/test_narrative_contract.py` — детерминизм шаблона,
  проверка claims/disclosures/лимита длины.
- `tests/unit/test_narrative_service.py` — fallback на ошибки и
  невалидный ответ, сборка запроса только из видимого письма,
  неизменность `state_hash`.
- `tests/unit/test_narrative_config.py` — валидация YAML, запрет
  секретов и неизвестных полей, `extra_body`, отсутствие ключа без
  сети, передача `extra_body` в клиент.
- `tests/unit/test_narrative_cache.py` — LRU, персистентность,
  повреждённый кэш, путь рядом с сейвами.
- `tests/unit/test_narrative_llm.py` — JSON-схема и fence, защита от
  prompt injection, кэш, ретраи, circuit breaker, `extra_body`,
  ошибки транспорта и лимит размера ответа.
- Ручной smoke против локального `llama.cpp`
  (`http://127.0.0.1:1337/v1`): письмо `msg_000001` даёт
  `source=llm`, `degraded=False`, валидный русский JSON,
  `state_hash` не меняется; повторный вызов обслуживается кэшем.

## Ссылки

- `docs/architecture.md`, раздел 19.
- `docs/adr/0008-llm-narrative-port.md`.
- `AGENTS.md`, разделы 3.1, 3.2, 3.6, 10, 11.
