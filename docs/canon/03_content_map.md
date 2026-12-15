# Карта контента

> **Статус:** канонический контент Волны 0 перенесён в `content/`
> (`content_version` `0.2.0`, схема сейва 5). Документ сохраняет проект
> карты и отмечает оставшиеся пробелы; пункты со статусом `TODO` ещё не
> реализованы.
> **Область:** какие файлы, ID и ключи локализации появились после
> переноса паспортов в исполнимый контент.
> **Важно:** источник истины — `content/`, `balance.yaml` и ADR. Карта
> 61 провинции остаётся заглушкой до волны мира.

---

## 1. Текущее состояние

| Что | Сейчас | Статус |
|---|---|---|
| `content_version` | `0.2.0` | Канонический контент Волны 0 |
| `schema_version` сейва | `5` | Актуальная схема (ADR-0019, ADR-0020) |
| Роды | 7 канонических | Канон |
| Персонажи | 35 канонических | Канон |
| Черты | 30 канонических | Канон, эффекты — `TODO(engine)` |
| Законы | 1 (`agnatic_primogeniture`) | Реализован; остальные три — только паспорта (ADR-0021) |
| Сообщения | 32 (`20 + 10 + 2`) | Канон |
| Письма | 10 тем | Канон |
| Действия | 5 | Канон |
| Карта | 61 провинция, сгенерирована | Не канон |

**Вывод:** паспорта Волны 0 перенесены в YAML, локализацию и линт.
Динамические имена, тело письма, выбор получателя, эффекты денег и
отношений, женское наследование и усыновление остаются `TODO(engine)`.

---

## 2. Файлы контента

| Файл | Что в нём | Схема | Статус |
|---|---|---|---|
| `content/core/families.yaml` | 7 родов, 35 персонажей, стартовые персонажи | `FamilyDocument` | Загружено; бонусы, штрафы, цели, страхи и тайны — `TODO(schema)` |
| `content/core/traits.yaml` | 30 черт | `TraitDocument` | Загружено; `effects` — `TODO(engine)` |
| `content/core/laws.yaml` | 1 реализованный закон; 4 закона в паспортах | `LawDocument` | Загружено; `patches`, `status`, `default` — `TODO(engine)` (ADR-0021) |
| `content/messages/core.yaml` | 32 `MessageSpec`: 20 входящих + 10 ответных + 2 системных | `MessageDocument` | Загружено; динамические имена, суммы и тело письма — `TODO(engine)` |
| `content/letters/core.yaml` | 10 тем писем; ответные письма — в `messages/core.yaml` | `LetterDocument` | Загружено; выбор получателя и условия — `TODO(engine)` |
| `content/actions/core.yaml` | 5 действий | `ActionDocument` | Загружено; требования и условия — `TODO(engine)` |
| `content/core/gens.yaml` *(не создан)* | Метаданные родов: сословие, репутация, связи | — | Расширен `families.yaml` (ADR-0020); бонусы и обязательства — `TODO(schema)` |
| `content/core/offices.yaml` *(не создан)* | Должности, требования, доступ | — | Office ID валидируются через локализацию `office.<id>`; требования — `TODO(engine)` |
| `content/core/names.yaml` *(не создан)* | Процедурные имена и прозвища | — | `TODO(engine)` |
| `content/localization/ru.yaml` | Все ключи канона | Есть | Загружено; тестовые ключи удалены |
| `content/manifest.yaml` | Список файлов и версия | Есть | `0.2.0`, схема 5 |
| `content/scenarios/start_300bc.yaml` | Стартовый сценарий | Есть | Не канон; ждёт волну мира |

### 2.1. Решение по `gens.yaml`

Новый файл **не** добавляется: метаданные рода живут в
`content/core/families.yaml` (ADR-0020):

```yaml
dynasties:
  - id: gens_claudia
    succession_law: agnatic_primogeniture
    social_class: patrician
    start_character: char_appius_claudius_caecus
    reputation: {plebs: -30, senate: 40, army: 10, priests: 15}
    relations: {gens_cornelia: 10, gens_fabia: -40}
    members: [...]
```

Причина: род и его дерево — одна сущность, а `manifest.yaml` уже
подключает `families.yaml`. Новый файл нужен только если метаданные
станут самостоятельным доменом.

---

## 3. Реестр ID

### 3.1. Роды (7)

| ID | Русское имя | Сословие | Стартовый персонаж |
|---|---|---|---|
| `gens_claudia` | Клавдии | Патриции | `char_appius_claudius_caecus` |
| `gens_cornelia` | Корнелии | Патриции | `char_lucius_cornelius_scipio_barbatus` |
| `gens_fabia` | Фабии | Патриции | `char_quintus_fabius_maximus_rullianus` |
| `gens_valeria` | Валерии | Патриции | `char_lucius_valerius` |
| `gens_aemilia` | Эмилии | Патриции | `char_lucius_aemilius` |
| `gens_licinia` | Лицинии | Плебеи | `char_gaius_licinius_stolo_minor` |
| `gens_marcia` | Марции | Плебеи | `char_gaius_marcius_rutilus_censorinus` |

### 3.2. Персонажи (35)

**Клавдии (5):**

- `char_appius_claudius_caecus` — играбельный, 50
- `char_publius_claudius` — играбельный, 32
- `char_gaius_claudius` — играбельный, 25
- `char_fabia_claudia` — жена, 50
- `char_claudia_minor` — дочь, 18

**Корнелии (5):**

- `char_lucius_cornelius_scipio_barbatus` — играбельный, 45
- `char_gnaeus_cornelius` — играбельный, 35
- `char_publius_cornelius` — играбельный, 22
- `char_aemilia_cornelia` — жена, 40
- `char_cornelia` — дочь, 17

**Фабии (5):**

- `char_quintus_fabius_maximus_rullianus` — играбельный, 55
- `char_marcus_fabius` — играбельный, 38
- `char_gaius_fabius` — играбельный, 28
- `char_valeria_fabia` — жена, 55
- `char_fabia` — дочь, 20

**Валерии (5):**

- `char_marcus_valerius_corvus` — играбельный, 71
- `char_lucius_valerius` — играбельный, 40, стартовый по умолчанию
- `char_publius_valerius` — играбельный, 30
- `char_cornelia_valeria` — жена, 55
- `char_valeria` — дочь, 22

**Эмилии (5):**

- `char_lucius_aemilius` — играбельный, 48
- `char_marcus_aemilius` — играбельный, 35
- `char_gaius_aemilius` — играбельный, 25
- `char_marcia_aemilia` — жена, 43
- `char_aemilia` — дочь, 17

**Лицинии (5):**

- `char_gaius_licinius_stolo_minor` — играбельный, 55
- `char_publius_licinius` — играбельный, 35
- `char_marcus_licinius` — играбельный, 28
- `char_marcia_licinia` — жена, 52
- `char_licinia` — дочь, 19

**Марции (5):**

- `char_gaius_marcius_rutilus_censorinus` — играбельный, 50
- `char_lucius_marcius` — играбельный, 38
- `char_quintus_marcius` — играбельный, 25
- `char_licinia_marcia` — жена, 45
- `char_marcia` — дочь, 16

### 3.3. Черты (30)

**Положительные (12):**

`energetic`, `quick_witted`, `cunning`, `pious`, `brave`, `honest`,
`eloquent`, `curious`, `obedient`, `cheerful`, `generous`, `wise`.

**Отрицательные (12):**

`lazy`, `melancholic`, `drunkard`, `gambler`, `lecherous`, `cruel`,
`cowardly`, `proud`, `greedy`, `spendthrift`, `rebellious`, `sickly`.

**Нейтральные (6):**

`mischievous`, `thoughtful`, `quarrelsome`, `quiet`, `spoiled`,
`downtrodden`.

### 3.4. Законы (4)

| ID | Русское имя | Статус |
|---|---|---|
| `agnatic_primogeniture` | Агнатическое первородство | Реализован |
| `agnatic_seniority` | Агнатическое старшинство | `TODO(engine)` |
| `male_preference_primogeniture` | Первородство с предпочтением мужчин | `TODO(engine)` |
| `adoptive_agnatic` | Агнатическое усыновление | `TODO(engine)` |

Все семь родов на старте используют `agnatic_primogeniture`; смена
закона — отдельная механика и ADR.

### 3.5. Сообщения (32)

#### 3.5.1. Входящие сюжетные (20)

| Категория | ID |
|---|---|
| Официальные (4) | `senate_summons`, `law_notice`, `office_appointment`, `election_report` |
| Административные (2) | `province_money_request`, `colleague_denunciation` |
| Военные (2) | `battle_victory_report`, `battle_defeat_report` |
| Личные (4) | `wife_request`, `friend_debt_plea`, `marriage_proposal`, `condolence_letter` |
| Экономические (2) | `steward_report`, `debt_report` |
| Религиозные (1) | `omen_report` |
| Политические (2) | `law_support_request`, `political_threat` |
| Внешние (1) | `ally_plea` |
| Слухи (1) | `scandal_rumor` |
| Срочные (1) | `slave_revolt` |

#### 3.5.2. Ответные письма (10)

| ID | Отправитель | Тема | Задержка |
|---|---|---|---:|
| `reply_from_wife` | `wife` | `letter_to_wife` | 1 |
| `reply_from_son` | `son` | `letter_to_son` | 1 |
| `reply_from_friend` | `friend` | `letter_to_friend` | 1 |
| `reply_from_client` | `client` | `letter_to_client` | 1 |
| `reply_from_senator` | `senator` | `letter_to_senator` | 2 |
| `reply_from_governor` | `provincial_governor` | `letter_to_governor` | 2 |
| `reply_about_harvest` | `estate_steward` | `ask_about_harvest` | 1 |
| `reply_about_senate` | `senator` | `ask_about_senate` | 2 |
| `reply_about_loan` | `creditor` | `request_loan` | 2 |
| `reply_about_marriage` | `family_kinsman` | `propose_marriage` | 2 |

Ответ — отдельный `MessageSpec` с `delivery: letter` и `replies: []`.
Отправитель ответа совпадает с получателем темы; это проверяет
`content_lint`.

#### 3.5.3. Системные уведомления (2)

| ID | Отправитель | Назначение |
|---|---|---|
| `kin_death_notice` | `estate_steward` | Смерть родственника при живом активном персонаже |
| `rivalry_notice` | `estate_steward` | Обида на решение о наследовании |

Оба ID требует `succession.py`; без них движок молча пропускает
уведомление. Тон — свидетельский, не всеведущий: управляющий видит
траур и слышит слухи, но не знает тайных мотивов.

**Итого:** 20 + 10 + 2 = 32 `MessageSpec`. Ответы и системные
уведомления — служебные, в авторский счёт «20 типов» не входят.


### 3.6. Письма (10)

| ID | Получатель | Ответ | ОД |
|---|---|---|---:|
| `letter_to_wife` | `wife` | `reply_from_wife` | 1 |
| `letter_to_son` | `son` | `reply_from_son` | 1 |
| `letter_to_friend` | `friend` | `reply_from_friend` | 1 |
| `letter_to_client` | `client` | `reply_from_client` | 1 |
| `letter_to_senator` | `senator` | `reply_from_senator` | 1 |
| `letter_to_governor` | `provincial_governor` | `reply_from_governor` | 1 |
| `ask_about_harvest` | `estate_steward` | `reply_about_harvest` | 1 |
| `ask_about_senate` | `senator` | `reply_about_senate` | 1 |
| `request_loan` | `creditor` | `reply_about_loan` | 1 |
| `propose_marriage` | `family_kinsman` | `reply_about_marriage` | 1 |

Все темы стоят 1 ОД в первом срезе. Свободного текста, выбора
конкретного адресата и цепочек ответов нет — это `TODO(engine)`.


### 3.7. Действия (5)

`family_time`, `consult_rumors`, `visit_archive`, `public_sacrifice`,
`inspect_estate`.

### 3.8. Корреспонденты (16)

| ID | Русское имя | Где используется |
|---|---|---|
| `senate_secretary` | Секретарь Сената | Официальные, выборы |
| `provincial_governor` | Наместник провинции | Просьбы провинции, письма наместнику |
| `estate_steward` | Управляющий имением | Хозяйство, бунт, системные уведомления |
| `family_kinsman` | Родственник | Семья, брак, соболезнования |
| `legion_legate` | Легат легиона | Военные донесения |
| `priest_college` | Жреческая коллегия | Знамения |
| `foreign_envoy` | Иноземный посол | Внешние дела |
| `creditor` | Заимодавец | Долги, заём |
| `political_ally` | Политический союзник | Законы, союзы |
| `political_rival` | Политический противник | Угрозы |
| `rumor_monger` | Городской шептун | Слухи |
| `wife` | Жена | Письма жене |
| `son` | Сын | Письма сыну |
| `friend` | Друг | Письма другу |
| `client` | Клиент | Письма клиенту |
| `senator` | Сенатор | Письма сенатору, Сенат |

`governor` не используется: канонический ID — `provincial_governor`.
Решение зафиксировано в ADR-0022.


### 3.9. Виды фактов и обязательств

Единый реестр фактов — [messages.md](passports/messages.md), раздел 12;
обязательств — раздел 13. Здесь сведены группы и добавлены факты
действий и движка, которых нет в сообщениях.

#### 3.9.1. Объективные факты сообщений (18)

| Группа | ID |
|---|---|
| Официальные (4) | `senate_session_called`, `law_passed`, `office_appointment_made`, `election_held` |
| Административные (2) | `province_harvest_failed`, `province_funds_missing` |
| Военные (2) | `battle_won`, `battle_lost` |
| Личные (2) | `friend_in_debt`, `marriage_offer_made` |
| Хозяйственные (2) | `harvest_sold`, `debt_due` |
| Религиозные (1) | `omen_seen` |
| Политические (2) | `law_debate_scheduled`, `political_threat_issued` |
| Внешние (1) | `ally_under_attack` |
| Слухи (1) | `wife_private_meeting` |
| Срочные (1) | `slaves_revolted` |

У `wife_request` и `condolence_letter` объективного факта нет: это
личные письма, а не событие мира.

#### 3.9.2. Последствия ответов (58)

| Сообщение | Кол-во | ID |
|---|---:|---|
| `senate_summons` | 3 | `senate_attendance_promised`, `senate_excuse`, `senate_absence` |
| `law_notice` | 3 | `law_acknowledged`, `law_protest`, `law_ignored` |
| `office_appointment` | 3 | `office_accepted`, `office_declined`, `office_terms_requested` |
| `election_report` | 2 | `election_congratulation`, `election_investigation` |
| `province_money_request` | 3 | `province_money_sent`, `province_investigation`, `province_money_refused` |
| `colleague_denunciation` | 3 | `denunciation_investigation`, `denunciation_confrontation`, `denunciation_buried` |
| `battle_victory_report` | 3 | `triumph_requested`, `legion_rewarded`, `victory_report_requested` |
| `battle_defeat_report` | 3 | `reinforcements_promised`, `retreat_ordered`, `defeat_explanation_requested` |
| `wife_request` | 3 | `family_visit`, `gift_sent`, `family_refusal` |
| `friend_debt_plea` | 3 | `loan_given`, `partial_loan`, `friend_debt_refused` |
| `marriage_proposal` | 3 | `marriage_considered`, `marriage_terms_requested`, `marriage_refused` |
| `condolence_letter` | 2 | `condolence_invitation`, `condolence_ignored` |
| `steward_report` | 3 | `steward_praised`, `estate_audit_ordered`, `steward_details_requested` |
| `debt_report` | 3 | `debt_paid`, `debt_negotiation_started`, `debt_default` |
| `omen_report` | 3 | `augur_consulted`, `public_sacrifice_made`, `omen_dismissed` |
| `law_support_request` | 3 | `law_bargain`, `law_terms_requested`, `law_support_refused` |
| `political_threat` | 3 | `threat_defied`, `threat_yielded`, `mediation_sought` |
| `ally_plea` | 3 | `ally_help_promised`, `ally_delayed`, `ally_refused` |
| `scandal_rumor` | 3 | `scandal_denied`, `scandal_investigation_started`, `scandal_ignored` |
| `slave_revolt` | 3 | `revolt_suppression_ordered`, `revolt_negotiation`, `revolt_ignored` |
| **Итого** | **58** | — |

#### 3.9.3. Факты действий (5)

`family_time_spent`, `rumors_consulted`, `archive_visited`,
`public_sacrifice_made`, `estate_inspected`.

`public_sacrifice_made` уже входит в 58 последствий `omen_report`: это
один и тот же ID, а не два разных.

#### 3.9.4. Системные факты (5)

`letter_sent`, `character_died`, `succession`, `rivalry`,
`obligation_expired`.

Это факты команд и движка, а не сообщений. `letter_sent` создаёт
`WriteLetterHandler`; остальные — наследование и планировщик.

#### 3.9.5. Обязательства (19)

`attend_senate`, `take_office`, `send_province_money`,
`reward_legion`, `send_reinforcements`, `pay_friend_debt`,
`marriage_negotiation`, `thank_condolence`, `debt_negotiation`,
`public_sacrifice`, `support_law`, `threat_negotiation`,
`send_ally_help`, `suppress_revolt`, `investigate_province`,
`investigate_denunciation`, `explain_defeat`, `estate_audit`,
`scandal_investigation`.

**Итого различных фактов:** 18 + 58 + 4 новых факта действий +
5 системных = **85**. Обязательств — **19**. Все ID стабильные,
`snake_case`, без русских букв.


---

## 4. Локализация

### 4.1. Обязательные ключи

| Объект | Ключи | Кол-во |
|---|---|---|
| Роды | `gens.<id>.name` | 7 |
| Персонажи | `character.<id>.name` | 35 |
| Черты | `trait.<id>.name`, `trait.<id>.description` | 60 |
| Законы | `law.<id>.name`, `law.<id>.description` | 8 |
| Сообщения | `message.<id>.text` | 32 |
| Ответы | `message.<id>.reply.<reply_id>` | 60 |
| Письма | `letter_topic.<id>.name`, `.description` | 20 |
| Действия | `action.<id>.name`, `.description` | 10 |
| Корреспонденты | `correspondent.<id>.name` | 16 |
| UI и ошибки | `ui.*`, `command.error.*`, `save.error.*` | 120 |
| Итого | — | ~370 |

`message.<id>.text` — это 20 входящих, 10 ответных писем и 2 системных
уведомления. 60 ответов — только у 20 входящих; у ответных писем
`replies: []`. Часть UI-ключей — замены существующих, а не добавления.

Подробная таблица в `passports/letters_actions_ui.md`, §8.1, содержит
160 ключей среза: 120 UI/ошибок и 40 контентных (20 тем писем,
10 ответных писем, 10 действий). Эти 40 уже входят в строки
«Сообщения», «Письма» и «Действия» выше и повторно не суммируются.


### 4.2. Пример дерева

```yaml
gens:
  gens_claudia:
    name: Клавдии
character:
  char_appius_claudius_caecus:
    name: Аппий Клавдий Цек
trait:
  cunning:
    name: Хитрый
    description: Умеет добиваться своего окольными путями.
law:
  agnatic_primogeniture:
    name: Агнатическое первородство
    description: Старший законный сын наследует дело и имя отца.
message:
  senate_summons:
    text: >-
      Сенат — главе рода. Постановлением Сената тебе надлежит явиться
      на заседание во вторую половину месяца.
    reply:
      attend: Явиться
      send_excuse: Прислать оправдание
      ignore: Оставить без ответа
letter_topic:
  letter_to_wife:
    name: Написать жене
    description: Спросить о доме, детях и хозяйстве.
action:
  family_time:
    name: Время с семьёй
    description: Провести время с женой и детьми, выслушать домашние дела.
correspondent:
  wife:
    name: Жена
ui:
  family:
    title: Семья и архив
```

### 4.3. Правила

- Не переиспользовать тестовые ключи.
- Не хардкодить русский текст в Python.
- Для каждого `message.<id>.text` должен быть `message.<id>.reply.<reply_id>`
  для каждого варианта ответа.
- Для каждого `letter_topic.<id>` должны быть `name` и `description`.
- Для каждого `action.<id>` должны быть `name` и `description`.
- Все ключи проверяются `content_lint`.

---

## 5. Версии и миграции

### 5.1. Версия контента

| Этап | `content_version` | Причина |
|---|---|---|
| Тестовый контент (архив) | `0.1.0` | Старые сейвы несовместимы (ADR-0019) |
| Сейчас | `0.2.0` | Канонические роды, персонажи, черты, закон, сообщения, письма и действия |
| После волны мира | `0.3.0` | Карта, провинции, державы |
| После экономики/войны | `0.4.0` | Новые домены |

`content_version` увеличивается при любом изменении контента, которое
влияет на сейв или отображение. Старые сейвы с другим
`content_version` сейчас **не загружаются** (строгая проверка).

### 5.2. Версия схемы сейва

| Этап | `schema_version` | Причина |
|---|---|---|
| Династия и архив (архив) | `4` | ADR-0018 |
| Сейчас | `5` | Статы, должности, репутация рода, эпитеты (ADR-0020) |
| Волна мира | `6` | Карта и владения |

Схема 5 реализована: новые поля рода и персонажа сохраняются, миграция
`4 → 5` заполняет их нейтральными значениями. Сейвы с `content_version`
`0.1.0` до миграции не доходят и отклоняются с `save.error.incompatible`.

### 5.3. Старые сейвы

- Тестовые сейвы `test_*` **не являются каноном**.
- Автоматическая миграция `test_*` → канонические ID не делается:
  это другой мир, другие персонажи, другая история.
- Новый контент не загружает старый сейв и показывает
  `save.error.incompatible` (ADR-0019).
- Ручные сейвы пользователей не удаляются автоматически; они остаются
  на диске, но совместимость с каноном не обещается.

---

## 6. Пробелы схемы

| № | Пробел | Что нужно | Статус |
|---|---|---|---|
| 1 | Метаданные рода | сословие, бонусы, штрафы, репутация, связи, обязательство | Сословие, репутация и связи — ADR-0020; бонусы, штрафы и обязательства — `TODO(schema)` |
| 2 | Статы персонажа | Virtus, Prudentia, Gratia, Astutia, Fama, Pietas | Реализовано (ADR-0020) |
| 3 | Должности | текущая должность, бывшие должности, доступ | ID и бывшие должности — ADR-0020; требования и доступ — `TODO(engine)` |
| 4 | Эпитеты | прозвища и статусы, не черты | ID — ADR-0020; эффекты — `TODO(engine)` |
| 5 | Цели и страхи | публичная цель, скрытый страх | `TODO(schema)` |
| 6 | Тайны | secret fact, уровень секретности, раскрытие | `TODO(schema)` |
| 7 | Брак | spouse, natal gens, sine manu / cum manu | `spouse`, `natal_gens` и роли жён — ADR-0020; `cum manu` — `TODO(schema)` |
| 8 | Эффекты черт | RulePatch или отдельный effect list | `TODO(engine)` |
| 9 | Патчи законов | `set/add/multiply`, источник, отмена | `TODO(engine)`; см. ADR-0021 |
| 10 | Шаблоны сообщений | динамические имена, суммы, даты | `TODO(engine)` |
| 11 | Эффекты сообщений | деньги, отношения, репутация, завершение обязательств | Факты и обязательства реализованы; деньги и отношения — `TODO(engine)` |
| 12 | Тело письма | текст, который игрок пишет | `TODO(engine)` |
| 13 | Выбор получателя | конкретный персонаж вместо роли | `TODO(engine)` |
| 14 | Требования действий | условия, кулдауны, стоимость ресурсов | `TODO(engine)` |
| 15 | Процедурные браки и рождения | генерация жён, детей, имён | `TODO(engine)` |
| 16 | Женское наследование | активная женщина, передача рода | `TODO(engine)` + ADR |
| 17 | Усыновление | Adoption entity, дата, ратификация | `TODO(engine)` + ADR |
| 18 | Стартовые активы и долги | деньги рода, долг, имение | `TODO(economy)` |
| 19 | Репутация рода | 4 группы, -100..+100 | Реализовано (ADR-0020) |
| 20 | Связи родов | друзья, враги, клиенты, патроны | Симметричные связи реализованы (ADR-0020); клиенты и патроны — `TODO(engine)` |

---

## 7. Связанные ADR

| ADR | Тема | Статус |
|---|---|---|
| [`0019-canonical-content-migration.md`](../adr/0019-canonical-content-migration.md) | Замена тестового контента и судьба старых сейвов | Принято |
| [`0020-gens-and-character-metadata.md`](../adr/0020-gens-and-character-metadata.md) | Метаданные рода, статы, должности, эпитеты | Принято |
| [`0021-succession-laws.md`](../adr/0021-succession-laws.md) | Четыре закона, женское наследование, усыновление | Принято (только `agnatic_primogeniture` в контенте) |
| [`0022-message-templates-and-effects.md`](../adr/0022-message-templates-and-effects.md) | Роли корреспондентов, тексты, эффекты и реестры сообщений | Принято |

ADR-0021 и ADR-0022 фиксируют границу исполнимого контента; расширение
движка для отложенных законов, шаблонов и эффектов требует нового ADR.

---

## 8. Content lint

`content_lint` и канонические тесты проверяют:

### 8.1. Количество и уникальность

- [x] 7 родов, 35 персонажей, 30 черт, 1 закон в контенте (4 в
      паспортах), 32 `MessageSpec` (20 входящих + 10 ответных + 2
      системных), 10 писем, 5 действий.
- [x] У 20 входящих сообщений ровно 3 ответа; всего 60 ключей
      `message.<id>.reply.<reply_id>`.
- [x] ID сообщений, писем, действий, черт и законов уникальны глобально;
      `reply.id` — только в пределах своего сообщения.
- [x] Нет ID, начинающихся с `test_`, в канонических файлах.
- [x] Все персонажи родились до 300 г. до н.э.: `birth_year < start_year`.
- [ ] Возраст на старте сверяется с паспортом вручную: отдельной
      проверки «возраст = паспорт» нет.

### 8.2. Ссылки

- [x] `father`/`mother` существуют в том же роде.
- [x] Пол родителей корректен.
- [x] Нет циклов в родительских связях.
- [x] `start_character` входит в род; `create_campaign` проверяет, что он жив.
- [x] Все `traits` существуют.
- [x] Все `law` в родах существуют и равны `agnatic_primogeniture`.
- [x] Все `reply_message` в письмах существуют.
- [x] `sender` ответного письма совпадает с получателем темы.
- [x] Все `correspondent.*` ключи существуют.
- [ ] `subjects` фактов проверяются только по известным ID; роли и
      будущие сущности — `TODO(engine)`.

### 8.3. Семья

- [x] В каждом роду 3 играбельных мужчины, жена и дочь.
- [x] Жёны — члены рода мужа, `natal_gens` отличается от рода.
- [x] Все дети ссылаются на отца из того же рода.
- [x] Мать, если указана, — женщина из того же рода.
- [x] Нет персонажа, который является своим предком.
- [x] Возраст родителей при рождении ребёнка не меньше 13 лет
      (`TODO(balance)`: точный минимум).

### 8.4. Черты

- [x] 12 положительных, 12 отрицательных, 6 нейтральных.
- [x] У каждого персонажа 2–3 стартовые черты без повторов.
- [x] Нет взаимоисключающих пар.
- [x] У каждой черты есть `name` и `description`.

### 8.5. Тексты

- [x] У каждого сообщения, включая ответные и системные, есть `text`
      (`claim.statement_key`), и ключ существует.
- [x] У каждого reply есть локализационный ключ.
- [x] У ответных писем `replies: []`, и это проверено линтом.
- [ ] Нет пустых строк и заглушек без `TODO(content)` — проверяется
      выборочно, отдельного линта нет.
- [ ] Нет запрещённой лексики из `01_style.md` — отдельный линт не
      реализован.
- [ ] Нет сырых `0–100` и процентов в UI-ключах — отдельного линта нет.

### 8.6. Сейвы и детерминизм

- [x] Новый сейв на каноническом контенте имеет стабильный `state_hash`.
- [x] Загрузка сейва даёт тот же `state_hash`.
- [x] Новый старт для каждого из 7 родов не падает.
- [x] 400-летний idle-прогон не падает и завершается `GENS_EXTINCT`.
- [x] Старые тестовые сейвы отклоняются с `save.error.incompatible`.

---

## 9. Критерии приёмки переноса

Перенос в YAML завершён: контент загружается и проверяется. Доставка
сообщений, эффекты и отображение новых полей остаются `TODO(engine)`.

- [x] Все 7 родов и 35 персонажей загружаются.
- [x] Все 30 черт загружаются; эффекты — `TODO(engine)`.
- [x] Четыре закона описаны; нереализованные помечены и не выбираются.
- [x] Определены 20 входящих сообщений, 10 ответных писем и 2 системных
      уведомления; доставка в игре — `TODO(engine)`.
- [x] 10 тем писем ссылаются на ответные сообщения.
- [x] 5 действий загружаются: 4 в личной фазе, 1 в фазе экономики.
- [x] `content_lint` проходит.
- [x] `ruff`, `mypy`, `pytest` проходят.
- [x] `state_hash` детерминирован.
- [x] UI собирается только из `PlayerView`; статы, должности и репутация
      в UI ещё не выведены (`TODO(engine)`).
- [x] Игровые строки в Python отсутствуют: русский текст — в `ru.yaml`.
- [x] ADR-0019…0022 обновлены.
- [x] `content_version` поднят до `0.2.0`.

---

## 10. Открытые вопросы

| № | Вопрос | Текущее решение |
|---|---|---|
| 1 | Отдельный `gens.yaml` или расширение `families.yaml` | Расширение `families.yaml`; ADR-0020 |
| 2 | Схема 5 или 4 | Схема 5; ADR-0019, ADR-0020 |
| 3 | Судьба старых сейвов | Не мигрировать как канон; `save.error.incompatible`; ADR-0019 |
| 4 | Женское наследование | `TODO(engine)` + ADR |
| 5 | Усыновление | `TODO(engine)` + ADR |
| 6 | Динамические шаблоны сообщений | `TODO(engine)` + ADR |
| 7 | Процедурные имена | `TODO(engine)` + ADR |
| 8 | Точные балансные значения | `TODO(balance)` + simlab |
