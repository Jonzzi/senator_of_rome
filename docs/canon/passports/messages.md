# Паспорта сообщений

> **Статус:** проект Волны 0, `approved` для замысла.
> **Область:** 20 входящих типов сообщений первого среза: официальные,
> административные, военные, личные, хозяйственные, религиозные,
> политические, внешние, слухи и срочные. Плюс 10 ответных писем и
> 2 системных уведомления — раздел 18.
> **Источники:** Book 6, разделы 6.1–6.3; [01_style.md](../01_style.md);
> `src/senator_of_rome/content/schema.py`; `content/messages/core.yaml`.
> **Важно:** это шаблоны, а не экземпляры. Каждое сообщение создаётся
> фактом и утверждением (`Fact` + `Claim`), доставляется через канал и
> показывает игроку только то, что знает автор.

---

## 1. Как читать паспорт

### 1.1. Поля схемы

| Поле | Значение |
|---|---|
| `id` | Стабильный `snake_case` ID сообщения. |
| `category` | Одна из 10 категорий Book 6. |
| `channel` | `familia`, `clientela`, `amicitia`, `kin`, `women`, `public_life`. |
| `delivery` | `letter`, `rumor`, `personal`, `public`. |
| `sender` | ID корреспондента; имя берётся из `correspondent.<id>.name`. |
| `urgency` | 1–4. 4 — реагировать немедленно. |
| `importance` | 1–3. 3 — влияет на судьбу рода. |
| `reliability` | 1–3. 1 — слух или сомнительный источник. |
| `claim.truth` | `true`, `false`, `partial`, `unknown`. |
| `claim.secrecy` | `public`, `restricted`, `secret`. |
| `claim.display` | `exact`, `verbal`, `hidden`. |
| `claim.subjects` | Ссылки на сущности; в первом срезе — минимально. |
| `claim.data` | Значения для подстановки в текст. |
| `claim.fact_kind` | Объективный факт, который стоит за сообщением. |
| `replies` | Варианты ответа, их ОД и эффекты. |

### 1.2. Правила первого среза

- Ни одно сообщение не показывает объективную истину напрямую.
- `sender` — роль, а не конкретный персонаж. Конкретный человек
  подставляется позже через `TODO(engine)`.
- Текст не содержит имён и сумм, которых автор не знает.
- Точные суммы — только при `display: exact` и только в устах того, кто
  их действительно знает.
- `reliability` не показывается игроку числом; она влияет на слова и
  количество противоречий в тексте.
- `truth` не показывается игроку. Ложь видна из несостыковок, а не из
  пометки.
- Эффекты ответов используют только существующие типы:
  `create_fact`, `create_obligation`, `queue_message`, `adjust_ap`.

### 1.3. Каналы и доставка

| Канал | Кто использует | Пример |
|---|---|---|
| `familia` | Дом, жена, дети, управляющий | Просьба жены |
| `clientela` | Клиенты, наместники, легаты, управляющие | Просьба провинции |
| `amicitia` | Друзья, союзники, политические партнёры | Просьба о займе |
| `kin` | Родня, свойственники, брачные связи | Предложение брака |
| `women` | Женская половина дома и её сеть | Зарезервирован на волну семьи |
| `public_life` | Сенат, форум, жрецы, толпа | Вызов в Сенат |

`women` в первом срезе не используется: письма жены идут через
`familia`, слухи — через `public_life`. Канал остаётся в схеме и будет
задействован в волне браков и женских сетей.

### 1.4. Категории

| Категория | Кол-во | Сообщения |
|---|---:|---|
| `official` | 4 | `senate_summons`, `law_notice`, `office_appointment`, `election_report` |
| `administrative` | 2 | `province_money_request`, `colleague_denunciation` |
| `military` | 2 | `battle_victory_report`, `battle_defeat_report` |
| `personal` | 4 | `wife_request`, `friend_debt_plea`, `marriage_proposal`, `condolence_letter` |
| `economic` | 2 | `steward_report`, `debt_report` |
| `religious` | 1 | `omen_report` |
| `political` | 2 | `law_support_request`, `political_threat` |
| `external` | 1 | `ally_plea` |
| `rumor` | 1 | `scandal_rumor` |
| `urgent` | 1 | `slave_revolt` |
| **Итого** | **20** | — |

10 ответных писем и 2 системных уведомления в эти 20 не входят:
это служебные `MessageSpec`. Всего в первом срезе — 32 определения.

### 1.5. Сводка

| ID | Кат. | Канал | Доставка | Отправитель | С/В/Н |
|---|---|---|---|---|---|
| `senate_summons` | official | public_life | letter | `senate_secretary` | 4/3/3 |
| `law_notice` | official | public_life | letter | `senate_secretary` | 1/2/3 |
| `office_appointment` | official | public_life | letter | `senate_secretary` | 3/3/3 |
| `election_report` | official | public_life | public | `senate_secretary` | 1/2/3 |
| `province_money_request` | administrative | clientela | letter | `provincial_governor` | 3/3/2 |
| `colleague_denunciation` | administrative | amicitia | letter | `political_ally` | 2/2/1 |
| `battle_victory_report` | military | clientela | letter | `legion_legate` | 2/3/2 |
| `battle_defeat_report` | military | clientela | letter | `legion_legate` | 4/3/2 |
| `wife_request` | personal | familia | letter | `wife` | 1/2/3 |
| `friend_debt_plea` | personal | amicitia | letter | `friend` | 3/2/3 |
| `marriage_proposal` | personal | kin | letter | `family_kinsman` | 1/2/3 |
| `condolence_letter` | personal | kin | letter | `family_kinsman` | 1/1/3 |
| `steward_report` | economic | clientela | letter | `estate_steward` | 1/2/2 |
| `debt_report` | economic | clientela | letter | `creditor` | 3/3/3 |
| `omen_report` | religious | public_life | letter | `priest_college` | 2/2/1 |
| `law_support_request` | political | amicitia | letter | `political_ally` | 2/3/2 |
| `political_threat` | political | amicitia | letter | `political_rival` | 3/3/2 |
| `ally_plea` | external | amicitia | letter | `foreign_envoy` | 3/3/2 |
| `scandal_rumor` | rumor | public_life | rumor | `rumor_monger` | 1/2/1 |
| `slave_revolt` | urgent | clientela | personal | `estate_steward` | 4/3/3 |

`С/В/Н` — срочность / важность / надёжность.

---

## 2. Официальные (4)

### 2.1. Вызов в Сенат

| Поле | Значение |
|---|---|
| **ID** | `senate_summons` |
| **Тип** | сообщение |
| **Категория** | `official` |
| **Канал** | `public_life` |
| **Доставка** | `letter` |
| **Отправитель** | `senate_secretary` |
| **Срочность / важность / надёжность** | 4 / 3 / 3 |
| **Canon level** | `game` |
| **Статус** | `approved` |
| **Утверждение** | `true`, `restricted`, `exact` |
| **Субъекты** | — |
| **Данные** | `session: war_with_samnites` |
| **Факт** | `senate_session_called`; `fact_data.session: war_with_samnites` |

**Текст:**

> Сенат — главе рода.
>
> Постановлением Сената тебе надлежит явиться на заседание во вторую
> половину месяца. Речь пойдёт о войне с самнитами и о расходах на
> легионы. Отсутствие будет истолковано как уклонение от долга перед
> Республикой.
>
> Сенат постановил.

**Ответы:**

| ID | ОД | Эффекты | Текст ответа |
|---|---:|---|---|
| `attend` | 0 | `create_fact` `senate_attendance_promised`; `create_obligation` `attend_senate` на 2 тика | Явлюсь в Сенат |
| `send_excuse` | 0 | `create_fact` `senate_excuse`; `create_obligation` `attend_senate` на 4 тика | Прислать оправдание |
| `ignore` | 0 | `create_fact` `senate_absence` | Оставить без ответа |

**Локализация:**

- `message.senate_summons.text`
- `message.senate_summons.reply.attend`
- `message.senate_summons.reply.send_excuse`
- `message.senate_summons.reply.ignore`

**Приёмка:**

- [ ] Сообщение доставляется в фазе писем.
- [ ] Ответ `attend` создаёт обязательство и факт.
- [ ] `ignore` фиксирует отсутствие, а не «ничего не произошло».
- [ ] Текст не зависит от конкретного имени персонажа.

---

### 2.2. Уведомление о законе

| Поле | Значение |
|---|---|
| **ID** | `law_notice` |
| **Категория** | `official` |
| **Канал** | `public_life` |
| **Доставка** | `letter` |
| **Отправитель** | `senate_secretary` |
| **Срочность / важность / надёжность** | 1 / 2 / 3 |
| **Canon level** | `game` |
| **Статус** | `approved` |
| **Утверждение** | `true`, `public`, `exact` |
| **Данные** | `law: roads` |
| **Факт** | `law_passed`; `fact_data.law: roads` |

**Текст:**

> Сенат — главе рода.
>
> Постановлением Сената принят закон о дорогах. Тебе надлежит
> ознакомиться с текстом и исполнить всё, что он требует от твоего
> рода. Нарушение будет рассматриваться как неуважение к Республике.
>
> Сенат постановил.

**Ответы:**

| ID | ОД | Эффекты | Текст ответа |
|---|---:|---|---|
| `acknowledge` | 0 | `create_fact` `law_acknowledged` | Ознакомиться |
| `protest` | 0 | `create_fact` `law_protest` | Заявить протест |
| `ignore` | 0 | `create_fact` `law_ignored` | Отложить |

**Локализация:**

- `message.law_notice.text`
- `message.law_notice.reply.acknowledge`
- `message.law_notice.reply.protest`
- `message.law_notice.reply.ignore`

**Приёмка:**

- [ ] Закон в тексте — пример; конкретный закон подставляется позже
      через `TODO(engine)`.
- [ ] Протест фиксируется как факт, а не как отмена закона.
- [ ] Текст не обещает механического эффекта, которого нет.

---

### 2.3. Назначение на должность

| Поле | Значение |
|---|---|
| **ID** | `office_appointment` |
| **Категория** | `official` |
| **Канал** | `public_life` |
| **Доставка** | `letter` |
| **Отправитель** | `senate_secretary` |
| **Срочность / важность / надёжность** | 3 / 3 / 3 |
| **Canon level** | `game` |
| **Статус** | `approved` |
| **Утверждение** | `true`, `restricted`, `exact` |
| **Данные** | `office: quaestor` |
| **Факт** | `office_appointment_made`; `fact_data.office: quaestor` |

**Текст:**

> Сенат — главе рода.
>
> Постановлением Сената ты назначен квестором. Тебе надлежит
> приступить к делам немедленно: казна ждёт отчёта, а твои коллеги —
> твоего слова. Отказ будет внесён в протокол.
>
> Сенат постановил.

**Ответы:**

| ID | ОД | Эффекты | Текст ответа |
|---|---:|---|---|
| `accept` | 0 | `create_fact` `office_accepted`; `create_obligation` `take_office` на 2 тика | Принять должность |
| `decline` | 0 | `create_fact` `office_declined` | Отказаться |
| `ask_terms` | 0 | `create_fact` `office_terms_requested`; `create_obligation` `take_office` на 4 тика | Запросить условия |

**Локализация:**

- `message.office_appointment.text`
- `message.office_appointment.reply.accept`
- `message.office_appointment.reply.decline`
- `message.office_appointment.reply.ask_terms`

**Приёмка:**

- [ ] Должность в тексте — пример; конкретная должность подставляется
      позже.
- [ ] Отказ фиксируется и не отменяет назначение задним числом.
- [ ] Принятие создаёт обязательство, а не мгновенно меняет карьеру.

---

### 2.4. Отчёт о выборах

| Поле | Значение |
|---|---|
| **ID** | `election_report` |
| **Категория** | `official` |
| **Канал** | `public_life` |
| **Доставка** | `public` |
| **Отправитель** | `senate_secretary` |
| **Срочность / важность / надёжность** | 1 / 2 / 3 |
| **Canon level** | `game` |
| **Статус** | `approved` |
| **Утверждение** | `true`, `public`, `exact` |
| **Данные** | `election: consuls` |
| **Факт** | `election_held`; `fact_data.election: consuls` |

**Текст:**

> Сенат — главе рода.
>
> Народное собрание завершило выборы. Консулами избраны те, о ком
> говорили в последние дни; списки вывешены на Форуме. Сенат напоминает,
> что долг перед Республикой не зависит от исхода голосования.
>
> Сенат постановил.

**Ответы:**

| ID | ОД | Эффекты | Текст ответа |
|---|---:|---|---|
| `congratulate` | 0 | `create_fact` `election_congratulation` | Поздравить избранных |
| `note` | 0 | — | Принять к сведению |
| `investigate` | 0 | `create_fact` `election_investigation` | Узнать, как голосовали |

**Локализация:**

- `message.election_report.text`
- `message.election_report.reply.congratulate`
- `message.election_report.reply.note`
- `message.election_report.reply.investigate`

**Приёмка:**

- [ ] Сообщение доставляется публично, а не как личное письмо.
- [ ] Имена избранных не выдумываются в тексте; они приходят из
      данных позже.
- [ ] Ответ `note` не создаёт факта.

---

## 3. Административные (2)

### 3.1. Просьба провинции о деньгах

| Поле | Значение |
|---|---|
| **ID** | `province_money_request` |
| **Категория** | `administrative` |
| **Канал** | `clientela` |
| **Доставка** | `letter` |
| **Отправитель** | `provincial_governor` |
| **Срочность / важность / надёжность** | 3 / 3 / 2 |
| **Canon level** | `game` |
| **Статус** | `approved` |
| **Утверждение** | `partial`, `restricted`, `exact` |
| **Данные** | `amount: 1000`, `province: latium` |
| **Факт** | `province_harvest_failed`; `fact_data.province: latium`, `fact_data.harvest: low` |

**Текст:**

> Урожай в провинции скуден. На хлеб для города нужно около {amount}
> денариев; без них начнётся голод, а за голодом — смута. Я не пришлю
> полного отчёта, пока не увижу денег: писцы боятся называть имена.
>
> Пришли, что можешь, и пришли скоро.

**Ответы:**

| ID | ОД | Эффекты | Текст ответа |
|---|---:|---|---|
| `send_money` | 0 | `create_fact` `province_money_sent`; `create_obligation` `send_province_money` на 2 тика | Отправить деньги |
| `send_investigator` | 0 | `create_fact` `province_investigation`; `create_obligation` `investigate_province` на 3 тика | Послать проверяющего |
| `refuse` | 0 | `create_fact` `province_money_refused` | Отказать |

**Локализация:**

- `message.province_money_request.text`
- `message.province_money_request.reply.send_money`
- `message.province_money_request.reply.send_investigator`
- `message.province_money_request.reply.refuse`

**Приёмка:**

- [ ] Сумма — пример и подставляется из данных.
- [ ] `truth: partial` не превращается в «всё ложь».
- [ ] `send_money` создаёт обязательство `send_province_money`, а не только
      факт: приказ ещё нужно исполнить.
- [ ] Проверка фиксируется как обязательство, а не мгновенный результат.
- [ ] Игрок не видит сырую надёжность источника.

---

### 3.2. Донос на коллегу

| Поле | Значение |
|---|---|
| **ID** | `colleague_denunciation` |
| **Категория** | `administrative` |
| **Канал** | `amicitia` |
| **Доставка** | `letter` |
| **Отправитель** | `political_ally` |
| **Срочность / важность / надёжность** | 2 / 2 / 1 |
| **Canon level** | `game` |
| **Статус** | `approved` |
| **Утверждение** | `partial`, `secret`, `hidden` |
| **Данные** | `amount: 700`, `province: latium` |
| **Факт** | `province_funds_missing`; `fact_data.amount: 700` |

**Текст:**

> Я не стану писать это в официальном письме. Квестор, которого ты
> знаешь, не всё вносит в книги. Часть денег ушла на сторону, и я могу
> назвать имена, но не на бумаге. Если ты начнёшь проверку, я скажу
> больше. Если нет — забудь это письмо.
>
> Решай скоро.

**Ответы:**

| ID | ОД | Эффекты | Текст ответа |
|---|---:|---|---|
| `investigate` | 0 | `create_fact` `denunciation_investigation`; `create_obligation` `investigate_denunciation` на 3 тика | Начать проверку |
| `confront` | 0 | `create_fact` `denunciation_confrontation` | Поговорить с квестором |
| `bury` | 0 | `create_fact` `denunciation_buried` | Замять дело |

**Локализация:**

- `message.colleague_denunciation.text`
- `message.colleague_denunciation.reply.investigate`
- `message.colleague_denunciation.reply.confront`
- `message.colleague_denunciation.reply.bury`

**Приёмка:**

- [ ] Донос не выдаёт имена и сумму в тексте.
- [ ] `display: hidden` скрывает числа, даже если они есть в данных.
- [ ] `bury` создаёт факт, а не «ничего не произошло».
- [ ] Есть пространство для ложного доноса в данных, а не в тексте.

---

## 4. Военные (2)

### 4.1. Отчёт о победе

| Поле | Значение |
|---|---|
| **ID** | `battle_victory_report` |
| **Категория** | `military` |
| **Канал** | `clientela` |
| **Доставка** | `letter` |
| **Отправитель** | `legion_legate` |
| **Срочность / важность / надёжность** | 2 / 3 / 2 |
| **Canon level** | `game` |
| **Статус** | `approved` |
| **Утверждение** | `partial`, `restricted`, `verbal` |
| **Данные** | `enemy: samnites` |
| **Факт** | `battle_won`; `fact_data.enemy: samnites`, `fact_data.losses: 1200` |

**Текст:**

> Враг разбит. Мы удержали поле и взяли лагерь; потерь у нас немного,
> но списки ещё не сведены. Солдаты ждут награды, а я жду твоего слова.
> Победа есть, но без денег она долго не проживёт.
>
> Пришли распоряжение.

**Ответы:**

| ID | ОД | Эффекты | Текст ответа |
|---|---:|---|---|
| `request_triumph` | 0 | `create_fact` `triumph_requested`; `create_obligation` `reward_legion` на 4 тика | Просить триумф |
| `reward_legion` | 0 | `create_fact` `legion_rewarded`; `create_obligation` `reward_legion` на 2 тика | Наградить легион |
| `demand_report` | 0 | `create_fact` `victory_report_requested` | Потребовать полный отчёт |

**Локализация:**

- `message.battle_victory_report.text`
- `message.battle_victory_report.reply.request_triumph`
- `message.battle_victory_report.reply.reward_legion`
- `message.battle_victory_report.reply.demand_report`

**Приёмка:**

- [ ] Потери не называются в тексте: легат их скрывает.
- [ ] Факт хранит настоящие потери, текст — нет.
- [ ] Триумф и награда — разные обязательства.
- [ ] Нет процентов и сырых чисел в тексте.

---

### 4.2. Отчёт о поражении

| Поле | Значение |
|---|---|
| **ID** | `battle_defeat_report` |
| **Категория** | `military` |
| **Канал** | `clientela` |
| **Доставка** | `letter` |
| **Отправитель** | `legion_legate` |
| **Срочность / важность / надёжность** | 4 / 3 / 2 |
| **Canon level** | `game` |
| **Статус** | `approved` |
| **Утверждение** | `partial`, `secret`, `verbal` |
| **Данные** | `enemy: samnites` |
| **Факт** | `battle_lost`; `fact_data.enemy: samnites`, `fact_data.losses: 3000` |

**Текст:**

> Легион разбит. Мы отошли к реке, но удержать позицию нечем: людей
> мало, снабжения нет. Я не знаю, сколько ещё продержимся. Пришли
> подкрепление или прикажи отступать — но реши сейчас, а не через месяц.
>
> Жду приказа.

**Ответы:**

| ID | ОД | Эффекты | Текст ответа |
|---|---:|---|---|
| `send_reinforcements` | 0 | `create_fact` `reinforcements_promised`; `create_obligation` `send_reinforcements` на 2 тика | Послать подкрепление |
| `order_retreat` | 0 | `create_fact` `retreat_ordered` | Приказать отступать |
| `demand_explanation` | 0 | `create_fact` `defeat_explanation_requested`; `create_obligation` `explain_defeat` на 3 тика | Потребовать объяснений |

**Локализация:**

- `message.battle_defeat_report.text`
- `message.battle_defeat_report.reply.send_reinforcements`
- `message.battle_defeat_report.reply.order_retreat`
- `message.battle_defeat_report.reply.demand_explanation`

**Приёмка:**

- [ ] Сообщение срочное и прерывает спокойное чтение писем.
- [ ] Настоящие потери скрыты, но факт их хранит.
- [ ] Отступление и подкрепление — разные факты.
- [ ] Нет обещания, что подкрепление придёт мгновенно.

---

## 5. Личные (4)

### 5.1. Просьба жены

| Поле | Значение |
|---|---|
| **ID** | `wife_request` |
| **Категория** | `personal` |
| **Канал** | `familia` |
| **Доставка** | `letter` |
| **Отправитель** | `wife` |
| **Срочность / важность / надёжность** | 1 / 2 / 3 |
| **Canon level** | `game` |
| **Статус** | `approved` |
| **Утверждение** | `true`, `restricted`, `verbal` |
| **Данные** | — |
| **Факт** | — |

**Текст:**

> Ты давно не был дома. Управляющий не смеет решать без тебя, а дети
> спрашивают об отце чаще, чем я успеваю отвечать. Я не прошу бросить
> дела. Я прошу приехать хотя бы на несколько дней.
>
> Будь здоров.

**Ответы:**

| ID | ОД | Эффекты | Текст ответа |
|---|---:|---|---|
| `come_home` | 1 | `create_fact` `family_visit` | Приехать домой |
| `send_gift` | 0 | `create_fact` `gift_sent` | Послать подарок |
| `refuse` | 0 | `create_fact` `family_refusal` | Отказать |

**Локализация:**

- `message.wife_request.text`
- `message.wife_request.reply.come_home`
- `message.wife_request.reply.send_gift`
- `message.wife_request.reply.refuse`

**Приёмка:**

- [ ] Текст не называет имя жены: оно приходит из отправителя.
- [ ] Приезд стоит ОД, подарок — нет.
- [ ] Отказ создаёт факт и последствия позже.
- [ ] Нет объяснения механики от лица персонажа.

---

### 5.2. Просьба друга о долге

| Поле | Значение |
|---|---|
| **ID** | `friend_debt_plea` |
| **Категория** | `personal` |
| **Канал** | `amicitia` |
| **Доставка** | `letter` |
| **Отправитель** | `friend` |
| **Срочность / важность / надёжность** | 3 / 2 / 3 |
| **Canon level** | `game` |
| **Статус** | `approved` |
| **Утверждение** | `true`, `restricted`, `verbal` |
| **Данные** | `amount: 1500` |
| **Факт** | `friend_in_debt`; `fact_data.amount: 1500` |

**Текст:**

> Я в долгах и не могу ждать. Заимодавец назначил срок, а у меня нет ни
> денег, ни земли, которую можно продать быстро. Если ты не поможешь, я
> потеряю дом. Я не прошу всё сразу — помоги сколько можешь.
>
> Помни, что я для тебя сделал.

**Ответы:**

| ID | ОД | Эффекты | Текст ответа |
|---|---:|---|---|
| `lend_full` | 0 | `create_fact` `loan_given`; `create_obligation` `pay_friend_debt` на 2 тика | Дать всю сумму |
| `lend_partial` | 0 | `create_fact` `partial_loan`; `create_obligation` `pay_friend_debt` на 2 тика | Дать часть |
| `refuse` | 0 | `create_fact` `friend_debt_refused` | Отказать |

**Локализация:**

- `message.friend_debt_plea.text`
- `message.friend_debt_plea.reply.lend_full`
- `message.friend_debt_plea.reply.lend_partial`
- `message.friend_debt_plea.reply.refuse`

**Приёмка:**

- [ ] Сумма не называется в тексте, потому что друг просит «сколько
      можешь».
- [ ] Частичная помощь — отдельный факт.
- [ ] Отказ не отменяет дружбу мгновенно, но создаёт последствия.

---

### 5.3. Предложение брака

| Поле | Значение |
|---|---|
| **ID** | `marriage_proposal` |
| **Категория** | `personal` |
| **Канал** | `kin` |
| **Доставка** | `letter` |
| **Отправитель** | `family_kinsman` |
| **Срочность / важность / надёжность** | 1 / 2 / 3 |
| **Canon level** | `game` |
| **Статус** | `approved` |
| **Утверждение** | `true`, `restricted`, `verbal` |
| **Данные** | `groom: candidate` |
| **Факт** | `marriage_offer_made`; `fact_data.groom: candidate` |

**Текст:**

> Мой род предлагает твоей дочери достойного мужа. Это не только союз
> домов: за ним стоят земля, клиенты и голоса, которые сейчас важнее
> слов. Приданое обсудим отдельно. Ответ нужен до конца месяца.
>
> Подумай о роде.

**Ответы:**

| ID | ОД | Эффекты | Текст ответа |
|---|---:|---|---|
| `consider` | 0 | `create_fact` `marriage_considered`; `create_obligation` `marriage_negotiation` на 4 тика | Обдумать предложение |
| `ask_terms` | 0 | `create_fact` `marriage_terms_requested` | Спросить об условиях |
| `refuse` | 0 | `create_fact` `marriage_refused` | Отказать |

**Локализация:**

- `message.marriage_proposal.text`
- `message.marriage_proposal.reply.consider`
- `message.marriage_proposal.reply.ask_terms`
- `message.marriage_proposal.reply.refuse`

**Приёмка:**

- [ ] Текст не выдумывает имя жениха.
- [ ] Приданое не обещается конкретной суммой.
- [ ] Отказ и согласие — факты, а не мгновенный брак.
- [ ] Брак как механика — `TODO(engine)`.

---

### 5.4. Соболезнование

| Поле | Значение |
|---|---|
| **ID** | `condolence_letter` |
| **Категория** | `personal` |
| **Канал** | `kin` |
| **Доставка** | `letter` |
| **Отправитель** | `family_kinsman` |
| **Срочность / важность / надёжность** | 1 / 1 / 3 |
| **Canon level** | `game` |
| **Статус** | `approved` |
| **Утверждение** | `true`, `restricted`, `verbal` |
| **Данные** | — |
| **Факт** | — |

**Текст:**

> Я узнал о твоей утрате и не стану искать слов, которых нет. В такие
> дни род держится не речами, а присутствием. Если тебе нужна помощь —
> пошли за мной. Если нет — я не буду навязываться.
>
> Да хранят тебя боги.

**Ответы:**

| ID | ОД | Эффекты | Текст ответа |
|---|---:|---|---|
| `thank` | 0 | `create_obligation` `thank_condolence` на 4 тика | Поблагодарить |
| `invite` | 0 | `create_fact` `condolence_invitation` | Позвать в дом |
| `ignore` | 0 | `create_fact` `condolence_ignored` | Не отвечать |

**Локализация:**

- `message.condolence_letter.text`
- `message.condolence_letter.reply.thank`
- `message.condolence_letter.reply.invite`
- `message.condolence_letter.reply.ignore`

**Приёмка:**

- [ ] Текст не называет умершего: это делает движок позже.
- [ ] Соболезнование не выдаёт причину смерти, которой автор не знает.
- [ ] Благодарность — обязательство, а не мгновенный эффект.
- [ ] Нет христианской лексики.

---

## 6. Хозяйственные (2)

### 6.1. Отчёт управляющего

| Поле | Значение |
|---|---|
| **ID** | `steward_report` |
| **Категория** | `economic` |
| **Канал** | `clientela` |
| **Доставка** | `letter` |
| **Отправитель** | `estate_steward` |
| **Срочность / важность / надёжность** | 1 / 2 / 2 |
| **Canon level** | `game` |
| **Статус** | `approved` |
| **Утверждение** | `partial`, `restricted`, `exact` |
| **Данные** | `amount: 3000` |
| **Факт** | `harvest_sold`; `fact_data.revenue: 3000`, `fact_data.province: latium` |

**Текст:**

> Урожай продан. Выручка — {amount} денариев; половину я уже пустил на
> соль, железо и ремонт давильни. Остальное ждёт твоего решения. Полный
> отчёт пришлю, когда писцы закончат книги.
>
> Жду распоряжений.

**Ответы:**

| ID | ОД | Эффекты | Текст ответа |
|---|---:|---|---|
| `praise` | 0 | `create_fact` `steward_praised` | Похвалить |
| `audit` | 0 | `create_fact` `estate_audit_ordered`; `create_obligation` `estate_audit` на 3 тика | Устроить проверку |
| `demand_details` | 0 | `create_fact` `steward_details_requested` | Потребовать подробный отчёт |

**Локализация:**

- `message.steward_report.text`
- `message.steward_report.reply.praise`
- `message.steward_report.reply.audit`
- `message.steward_report.reply.demand_details`

**Приёмка:**

- [ ] Сумма подставляется из данных.
- [ ] Текст не обещает, что отчёт будет полным.
- [ ] Проверка — обязательство, а не мгновенная находка.
- [ ] Управляющий не знает того, чего не может знать.

---

### 6.2. Отчёт о долге

| Поле | Значение |
|---|---|
| **ID** | `debt_report` |
| **Категория** | `economic` |
| **Канал** | `clientela` |
| **Доставка** | `letter` |
| **Отправитель** | `creditor` |
| **Срочность / важность / надёжность** | 3 / 3 / 3 |
| **Canon level** | `game` |
| **Статус** | `approved` |
| **Утверждение** | `true`, `secret`, `exact` |
| **Данные** | `amount: 2000` |
| **Факт** | `debt_due`; `fact_data.amount: 2000` |

**Текст:**

> Ты должен {amount} денариев. Срок — иды; я не стану ждать дольше.
> Если денег нет, я согласен обсудить другое обеспечение, но не отмену
> долга. Мой поверенный придёт за ответом.
>
> Помни, что долг — не просьба.

**Ответы:**

| ID | ОД | Эффекты | Текст ответа |
|---|---:|---|---|
| `pay` | 0 | `create_fact` `debt_paid` | Заплатить |
| `renegotiate` | 0 | `create_fact` `debt_negotiation_started`; `create_obligation` `debt_negotiation` на 2 тика | Обсудить отсрочку |
| `default` | 0 | `create_fact` `debt_default` | Не платить |

**Локализация:**

- `message.debt_report.text`
- `message.debt_report.reply.pay`
- `message.debt_report.reply.renegotiate`
- `message.debt_report.reply.default`

**Приёмка:**

- [ ] Сумма точная и подставляется из данных.
- [ ] Долг скрыт от посторонних: `secrecy: secret`.
- [ ] Отсрочка — обязательство, а не отмена долга.
- [ ] Неплатёж создаёт факт, а не мгновенное разорение.

---

## 7. Религиозное (1)

### 7.1. Знамение

| Поле | Значение |
|---|---|
| **ID** | `omen_report` |
| **Категория** | `religious` |
| **Канал** | `public_life` |
| **Доставка** | `letter` |
| **Отправитель** | `priest_college` |
| **Срочность / важность / надёжность** | 2 / 2 / 1 |
| **Canon level** | `game` |
| **Статус** | `approved` |
| **Утверждение** | `unknown`, `public`, `verbal` |
| **Данные** | `omen: birds` |
| **Факт** | `omen_seen`; `fact_data.omen: birds` |

**Текст:**

> Птицы летели не туда, и жрецы не нашли в этом доброго знака. Я не
> скажу тебе, что боги гневаются: я скажу, что они молчат. Принеси
> жертву и не откладывай — молчание дольше месяца римляне не терпят.
>
> Решай, пока не поздно.

**Ответы:**

| ID | ОД | Эффекты | Текст ответа |
|---|---:|---|---|
| `consult_augur` | 0 | `create_fact` `augur_consulted`; `create_obligation` `public_sacrifice` на 2 тика | Позвать авгура |
| `sacrifice_now` | 0 | `create_fact` `public_sacrifice_made` | Принести жертву сейчас |
| `dismiss` | 0 | `create_fact` `omen_dismissed` | Отмахнуться |

**Локализация:**

- `message.omen_report.text`
- `message.omen_report.reply.consult_augur`
- `message.omen_report.reply.sacrifice_now`
- `message.omen_report.reply.dismiss`

**Приёмка:**

- [ ] Текст не утверждает волю богов как факт.
- [ ] `truth: unknown` не означает «ложь».
- [ ] Жертва не даёт гарантированного эффекта.
- [ ] Нет христианской лексики.

---

## 8. Политические (2)

### 8.1. Просьба о поддержке закона

| Поле | Значение |
|---|---|
| **ID** | `law_support_request` |
| **Категория** | `political` |
| **Канал** | `amicitia` |
| **Доставка** | `letter` |
| **Отправитель** | `political_ally` |
| **Срочность / важность / надёжность** | 2 / 3 / 2 |
| **Canon level** | `game` |
| **Статус** | `approved` |
| **Утверждение** | `partial`, `restricted`, `verbal` |
| **Данные** | `law: roads` |
| **Факт** | `law_debate_scheduled`; `fact_data.law: roads` |

**Текст:**

> Я вношу закон, и мне нужны голоса. Ты получишь своё: место, имя или
> услугу, которую мы обсудим без свидетелей. Но если ты отвернёшься, я
> запомню это надолго.
>
> Ответ нужен до голосования.

**Ответы:**

| ID | ОД | Эффекты | Текст ответа |
|---|---:|---|---|
| `support` | 0 | `create_fact` `law_bargain`; `create_obligation` `support_law` на 4 тика | Поддержать закон |
| `negotiate` | 0 | `create_fact` `law_terms_requested` | Торговаться об условиях |
| `refuse` | 0 | `create_fact` `law_support_refused` | Отказать |

**Локализация:**

- `message.law_support_request.text`
- `message.law_support_request.reply.support`
- `message.law_support_request.reply.negotiate`
- `message.law_support_request.reply.refuse`

**Приёмка:**

- [ ] Обещание союзника не выдаётся за факт.
- [ ] Поддержка — обязательство, а не мгновенный голос.
- [ ] Отказ не отменяет закон.
- [ ] Нет слова «законопроект» в пользовательском тексте.

---

### 8.2. Политическая угроза

| Поле | Значение |
|---|---|
| **ID** | `political_threat` |
| **Категория** | `political` |
| **Канал** | `amicitia` |
| **Доставка** | `letter` |
| **Отправитель** | `political_rival` |
| **Срочность / важность / надёжность** | 3 / 3 / 2 |
| **Canon level** | `game` |
| **Статус** | `approved` |
| **Утверждение** | `partial`, `secret`, `hidden` |
| **Данные** | `law: roads` |
| **Факт** | `political_threat_issued`; `fact_data.law: roads` |

**Текст:**

> Если ты не поддержишь закон, мы не станем ждать следующего года. Твои
> долги, твои клиенты и твоя семья — всё это может стать предметом
> разговора в Сенате. Я не угрожаю. Я предупреждаю.
>
> Выбор за тобой.

**Ответы:**

| ID | ОД | Эффекты | Текст ответа |
|---|---:|---|---|
| `defy` | 0 | `create_fact` `threat_defied` | Ответить отказом |
| `yield` | 0 | `create_fact` `threat_yielded`; `create_obligation` `support_law` на 2 тика | Уступить |
| `negotiate` | 0 | `create_fact` `mediation_sought`; `create_obligation` `threat_negotiation` на 3 тика | Искать посредника |

**Локализация:**

- `message.political_threat.text`
- `message.political_threat.reply.defy`
- `message.political_threat.reply.yield`
- `message.political_threat.reply.negotiate`

**Приёмка:**

- [ ] Угроза может быть блефом: `truth: partial`.
- [ ] Уступка создаёт обязательство, а не мгновенную защиту.
- [ ] Отказ создаёт факт и будущую вражду.
- [ ] Нет современной политической лексики.

---

## 9. Внешнее (1)

### 9.1. Просьба союзника

| Поле | Значение |
|---|---|
| **ID** | `ally_plea` |
| **Категория** | `external` |
| **Канал** | `amicitia` |
| **Доставка** | `letter` |
| **Отправитель** | `foreign_envoy` |
| **Срочность / важность / надёжность** | 3 / 3 / 2 |
| **Canon level** | `game` |
| **Статус** | `approved` |
| **Утверждение** | `partial`, `restricted`, `verbal` |
| **Данные** | `people: samnites` |
| **Факт** | `ally_under_attack`; `fact_data.people: samnites` |

**Текст:**

> Наши враги собирают войско на границе. Мы держимся, но недолго. Ты
> обещал помощь, когда мы заключали союз; теперь время исполнить
> обещание. Если ты придёшь, мы выстоим. Если нет — нас не будет.
>
> Ждём гонца с ответом.

**Ответы:**

| ID | ОД | Эффекты | Текст ответа |
|---|---:|---|---|
| `send_help` | 0 | `create_fact` `ally_help_promised`; `create_obligation` `send_ally_help` на 4 тика | Обещать помощь |
| `delay` | 0 | `create_fact` `ally_delayed` | Отложить решение |
| `refuse` | 0 | `create_fact` `ally_refused` | Отказать |

**Локализация:**

- `message.ally_plea.text`
- `message.ally_plea.reply.send_help`
- `message.ally_plea.reply.delay`
- `message.ally_plea.reply.refuse`

**Приёмка:**

- [ ] Посол говорит «вы», а не «ты», если это предусмотрено стилем.
- [ ] Опасность может быть преувеличена: `truth: partial`.
- [ ] Помощь — обязательство, а не мгновенный союз.
- [ ] Текст не называет конкретного царя или народа, если их нет в
      данных.

---

## 10. Слух (1)

### 10.1. Слух о скандале

| Поле | Значение |
|---|---|
| **ID** | `scandal_rumor` |
| **Категория** | `rumor` |
| **Канал** | `public_life` |
| **Доставка** | `rumor` |
| **Отправитель** | `rumor_monger` |
| **Срочность / важность / надёжность** | 1 / 2 / 1 |
| **Canon level** | `game` |
| **Статус** | `approved` |
| **Утверждение** | `false`, `public`, `verbal` |
| **Данные** | `meeting: kinsman` |
| **Факт** | `wife_private_meeting`; `fact_data.meeting: kinsman` |

**Текст:**

> На форуме говорят, будто твоя жена принимает мужчину, когда тебя нет
> в городе. Имени не называют, но показывают на твой дом. Никто не
> ручается за правду. Я лишь передаю то, что слышал.
>
> Береги дом.

**Ответы:**

| ID | ОД | Эффекты | Текст ответа |
|---|---:|---|---|
| `deny` | 0 | `create_fact` `scandal_denied` | Отвергнуть слух |
| `investigate` | 0 | `create_fact` `scandal_investigation_started`; `create_obligation` `scandal_investigation` на 3 тика | Начать расследование |
| `ignore` | 0 | `create_fact` `scandal_ignored` | Не обращать внимания |

**Локализация:**

- `message.scandal_rumor.text`
- `message.scandal_rumor.reply.deny`
- `message.scandal_rumor.reply.investigate`
- `message.scandal_rumor.reply.ignore`

**Приёмка:**

- [ ] Текст не утверждает измену как факт.
- [ ] За слухом стоит реальная, но невинная встреча.
- [ ] Расследование раскрывает слои, а не выдаёт всё сразу.
- [ ] Нет пометки «ложь» в интерфейсе.

---

## 11. Срочное (1)

### 11.1. Восстание рабов

| Поле | Значение |
|---|---|
| **ID** | `slave_revolt` |
| **Категория** | `urgent` |
| **Канал** | `clientela` |
| **Доставка** | `personal` |
| **Отправитель** | `estate_steward` |
| **Срочность / важность / надёжность** | 4 / 3 / 3 |
| **Canon level** | `game` |
| **Статус** | `approved` |
| **Утверждение** | `true`, `restricted`, `exact` |
| **Данные** | `province: latium` |
| **Факт** | `slaves_revolted`; `fact_data.province: latium` |

**Текст:**

> Рабы подняли бунт. Они захватили давильню и убили надсмотрщика; у
> меня осталось несколько верных людей, но их слишком мало. Если помощь
> не придёт до конца месяца, имение будет потеряно, а хлеб — сожжён.
>
> Пришли людей. Немедленно.

**Ответы:**

| ID | ОД | Эффекты | Текст ответа |
|---|---:|---|---|
| `suppress` | 0 | `create_fact` `revolt_suppression_ordered`; `create_obligation` `suppress_revolt` на 1 тик | Подавить бунт |
| `negotiate` | 0 | `create_fact` `revolt_negotiation` | Начать переговоры |
| `ignore` | 0 | `create_fact` `revolt_ignored` | Не вмешиваться |

**Локализация:**

- `message.slave_revolt.text`
- `message.slave_revolt.reply.suppress`
- `message.slave_revolt.reply.negotiate`
- `message.slave_revolt.reply.ignore`

**Приёмка:**

- [ ] Сообщение срочное и доставляется лично, а не почтой.
- [ ] Текст не обещает, что бунт подавлен.
- [ ] Переговоры — отдельный факт, а не «мягкое подавление».
- [ ] Нет анахронизмов вроде «Спартак» в тексте.

---

## 12. Реестр фактов

Эти ID используются в `claim.fact_kind` и `create_fact.kind`. Все они —
латиница, `snake_case`, стабильные.

**Официальные:**

`senate_session_called`, `law_passed`, `office_appointment_made`,
`election_held`.

**Административные:**

`province_harvest_failed`, `province_funds_missing`.

**Военные:**

`battle_won`, `battle_lost`.

**Личные:**

`friend_in_debt`, `marriage_offer_made`.

**Хозяйственные:**

`harvest_sold`, `debt_due`.

**Религиозные:**

`omen_seen`.

**Политические:**

`law_debate_scheduled`, `political_threat_issued`.

**Внешние:**

`ally_under_attack`.

**Слухи:**

`wife_private_meeting`.

**Срочные:**

`slaves_revolted`.

**Действия и движок:**

`letter_sent`, `family_time_spent`, `rumors_consulted`, `archive_visited`,
`estate_inspected`, `character_died`, `succession`, `rivalry`,
`obligation_expired`.

`public_sacrifice_made` уже перечислен ниже, в последствиях
`omen_report`: это один и тот же факт, а не второй ID.

**Последствия ответов:**

`senate_attendance_promised`, `senate_excuse`, `senate_absence`,
`law_acknowledged`, `law_protest`, `law_ignored`, `office_accepted`,
`office_declined`, `office_terms_requested`, `election_congratulation`,
`election_investigation`, `province_money_sent`, `province_money_refused`,
`province_investigation`, `denunciation_investigation`,
`denunciation_confrontation`, `denunciation_buried`, `triumph_requested`,
`legion_rewarded`, `victory_report_requested`, `reinforcements_promised`,
`retreat_ordered`, `defeat_explanation_requested`, `family_visit`,
`gift_sent`, `family_refusal`, `loan_given`, `partial_loan`,
`friend_debt_refused`, `marriage_considered`, `marriage_terms_requested`,
`marriage_refused`, `condolence_invitation`, `condolence_ignored`,
`steward_praised`, `estate_audit_ordered`, `steward_details_requested`,
`debt_paid`, `debt_negotiation_started`, `debt_default`, `augur_consulted`,
`public_sacrifice_made`, `omen_dismissed`, `law_bargain`,
`law_terms_requested`, `law_support_refused`, `threat_defied`,
`threat_yielded`, `mediation_sought`, `ally_help_promised`, `ally_delayed`,
`ally_refused`, `scandal_denied`, `scandal_investigation_started`,
`scandal_ignored`, `revolt_suppression_ordered`, `revolt_negotiation`,
`revolt_ignored`.

---

## 13. Реестр обязательств

| ID | Что значит | Срок по умолчанию |
|---|---|---:|
| `attend_senate` | Явиться в Сенат | 2–4 тика |
| `take_office` | Принять должность | 2–4 тика |
| `send_province_money` | Отправить деньги в провинцию | 2 тика |
| `reward_legion` | Наградить легион или добиться триумфа | 2–4 тика |
| `send_reinforcements` | Послать подкрепление | 2 тика |
| `pay_friend_debt` | Помочь другу с долгом | 2 тика |
| `marriage_negotiation` | Вести переговоры о браке | 4 тика |
| `thank_condolence` | Ответить на соболезнование | 4 тика |
| `debt_negotiation` | Договориться об отсрочке | 2 тика |
| `public_sacrifice` | Принести публичную жертву | 2 тика |
| `support_law` | Поддержать закон | 2–4 тика |
| `threat_negotiation` | Искать посредника или договориться | 3 тика |
| `send_ally_help` | Помочь союзнику | 4 тика |
| `suppress_revolt` | Подавить восстание | 1 тик |
| `investigate_province` | Проверить провинцию | 3 тика |
| `investigate_denunciation` | Проверить донос | 3 тика |
| `explain_defeat` | Потребовать объяснений за поражение | 3 тика |
| `estate_audit` | Проверить имение | 3 тика |
| `scandal_investigation` | Расследовать слух | 3 тика |

Все ID — `snake_case`, стабильные, без русских букв. Сроки — `TODO(balance)`.

---

## 14. Локализация

### 14.1. Тексты

32 ключа `message.<id>.text`: 20 входящих, 10 ответных писем
(`reply_from_*`, `reply_about_*`) и 2 системных уведомления
(`kin_death_notice`, `rivalry_notice`).

20 входящих:

`message.senate_summons.text`, `message.law_notice.text`,
`message.office_appointment.text`, `message.election_report.text`,
`message.province_money_request.text`, `message.colleague_denunciation.text`,
`message.battle_victory_report.text`, `message.battle_defeat_report.text`,
`message.wife_request.text`, `message.friend_debt_plea.text`,
`message.marriage_proposal.text`, `message.condolence_letter.text`,
`message.steward_report.text`, `message.debt_report.text`,
`message.omen_report.text`, `message.law_support_request.text`,
`message.political_threat.text`, `message.ally_plea.text`,
`message.scandal_rumor.text`, `message.slave_revolt.text`.

Остальные 12 ключей перечислены в §18.

### 14.2. Ответы

60 ключей вида `message.<id>.reply.<reply_id>`: по 3 у каждого из
20 входящих. 58 ответов создают факт; `election_report.reply.note` и
`condolence_letter.reply.thank` — без факта. Полный список — в
разделах выше и в [03_content_map.md](../03_content_map.md), §3.9.2.

### 14.3. Корреспонденты

16 ключей `correspondent.<id>.name`:

`senate_secretary`, `provincial_governor`, `estate_steward`,
`family_kinsman`, `legion_legate`, `priest_college`, `foreign_envoy`,
`creditor`, `political_ally`, `political_rival`, `rumor_monger`, `wife`,
`son`, `friend`, `client`, `senator`.

`governor` не используется: канонический ID — `provincial_governor`.
Решение зафиксировано в ADR-0022; старый ID удалён вместе с тестовым
контентом, а не переименован.


### 14.4. Правила

- Русский текст — только в `ru.yaml`.
- В коде — только ключи.
- Для каждого сообщения есть `text` и все `reply`-ключи.
- Плейсхолдеры — только именованные и только из `claim.data`.
- Числа в тексте — через `{amount}`, `{revenue}` и только при
  `display: exact`.

---

## 15. Схема и движок

| № | Пробел | Что нужно | Статус |
|---|---|---|---|
| 1 | Динамические имена | Подстановка имени персонажа в текст | `TODO(engine)` |
| 2 | Конкретный отправитель | Роль → живой персонаж | `TODO(engine)` |
| 3 | Выбор экземпляра | Один тип → много разных писем | `TODO(engine)` |
| 4 | Эффекты ответов | Деньги, отношения, репутация, отмена обязательств | `TODO(engine)` |
| 5 | Шаблоны данных | Суммы, даты, названия провинций | `TODO(engine)` |
| 6 | Условия ответа | Ответ доступен только при ресурсе/отношении | `TODO(engine)` |
| 7 | Цепочки | Ответ создаёт новое письмо через `queue_message` | Поддержано |
| 8 | Сроки | `create_obligation` с `due_in_ticks` | Поддержано |
| 9 | Скрытые данные | `display: hidden` | Поддержано |
| 10 | Ложь | `truth: false` и `partial` | Поддержано |
| 11 | Отправитель письма | `sender` в `MessageSpec` | Поддержано |
| 12 | Письма-ответы | `LetterTopicSpec.reply_message` | 10 отдельных `MessageSpec`, раздел 18 | Поддержано |

**Правило:** сообщение не меняет мир напрямую. Оно создаёт факты,
обязательства и очередь писем; остальное делают домены.

---

## 16. Общие критерии приёмки

- [ ] 32 `MessageSpec`: 20 входящих, 10 ответных писем, 2 системных
      уведомления.
- [ ] 20 входящих: 4 официальных, 2 административных, 2 военных,
      4 личных, 2 хозяйственных, 1 религиозное, 2 политических,
      1 внешнее, 1 слух, 1 срочное.
- [ ] У каждого входящего есть `text` и все `reply`-ключи (60 ключей).
- [ ] У 10 ответных писем `sender` совпадает с получателем темы.
- [ ] `kin_death_notice` и `rivalry_notice` идут от `estate_steward`
      и не выдают тайну, которой он не знает.
- [ ] У каждого `sender` существует в `correspondent.*` (16 ролей).
- [ ] Все `fact_kind` и `create_fact.kind` — из реестра.
- [ ] Все `create_obligation.kind` — из реестра.
- [ ] Все `queue_message.message_id`, если появятся, существуют.
- [ ] Нет сырых 0–100 и процентов в текстах.
- [ ] Нет современной игровой и политической лексики.
- [ ] Ложь и слухи не выдаются за истину.
- [ ] Срочные сообщения отличаются от обычных писем.
- [ ] Все тексты проходят `content_lint`.

---

## 17. Открытые вопросы

| № | Вопрос | Текущее решение |
|---|---|---|
| 1 | Сколько ответов на сообщение? | 3; в первом срезе — 60 ключей, 58 создают факт |
| 2 | Должен ли каждый ответ что-то менять? | Нет; «принять к сведению» может не создавать факта |
| 3 | Как показывать срочность? | Порядком в очереди и оформлением, не числом |
| 4 | Как показывать надёжность? | Словами автора, не полем |
| 5 | Нужен ли `women`-канал в первом срезе? | Нет; зарезервирован |
| 6 | Нужны ли отдельные письма-ответы на 10 тем? | Да, 10 `MessageSpec` в §18; роль → персонаж — `TODO(engine)` |
| 7 | Нужны ли имена в текстах? | Да, через `TODO(engine)` |
| 8 | Нужны ли проценты в текстах? | Нет, только слова |

---

## 18. Ответные письма и системные уведомления

### 18.1. Ответные письма (10)

Каждое ответное письмо — отдельный `MessageSpec` с `delivery: letter` и
`replies: []`. `sender` совпадает с получателем темы; `content_lint`
обязан это проверять. Тексты — в
[letters_actions_ui.md](letters_actions_ui.md), раздел 4; ниже —
паспортные поля.

| ID | Отправитель | Тема | Категория | Канал | Утверждение | С/В/Н |
|---|---|---|---|---|---|---|
| `reply_from_wife` | `wife` | `letter_to_wife` | `personal` | `familia` | `true`, `restricted`, `verbal` | 1/1/3 |
| `reply_from_son` | `son` | `letter_to_son` | `personal` | `familia` | `true`, `restricted`, `verbal` | 1/2/3 |
| `reply_from_friend` | `friend` | `letter_to_friend` | `personal` | `amicitia` | `partial`, `restricted`, `verbal` | 1/1/2 |
| `reply_from_client` | `client` | `letter_to_client` | `administrative` | `clientela` | `true`, `restricted`, `verbal` | 1/1/2 |
| `reply_from_senator` | `senator` | `letter_to_senator` | `political` | `amicitia` | `partial`, `restricted`, `verbal` | 1/2/1 |
| `reply_from_governor` | `provincial_governor` | `letter_to_governor` | `administrative` | `clientela` | `partial`, `restricted`, `verbal` | 1/2/2 |
| `reply_about_harvest` | `estate_steward` | `ask_about_harvest` | `economic` | `clientela` | `partial`, `restricted`, `verbal` | 1/2/2 |
| `reply_about_senate` | `senator` | `ask_about_senate` | `political` | `amicitia` | `partial`, `restricted`, `verbal` | 1/2/1 |
| `reply_about_loan` | `creditor` | `request_loan` | `economic` | `amicitia` | `true`, `secret`, `verbal` | 2/2/3 |
| `reply_about_marriage` | `family_kinsman` | `propose_marriage` | `personal` | `kin` | `true`, `restricted`, `verbal` | 1/2/2 |

`С/В/Н` — срочность / важность / надёжность.

У ответов нет `claim.fact_kind`: письмо свидетельствует о разговоре, но
не создаёт нового объективного факта. Задержка задаётся
`reply_delay_ticks` темы (1–2 тика).

**Приёмка:**

- [ ] 10 ответов загружаются как `MessageSpec`.
- [ ] `sender` ответа совпадает с получателем темы.
- [ ] `replies: []`: ответ нельзя продолжить в первом срезе.
- [ ] Текст не выдаёт сумму, имя или тайну, которых автор не знает.
- [ ] Ответ можно прочитать и сохранить в архив.

### 18.2. Системные уведомления (2)

Эти ID требует `succession.py`: без них смерть родственника и обида на
наследование остаются без письма.

| ID | Отправитель | Категория | Канал | Доставка | Утверждение | С/В/Н | Назначение |
|---|---|---|---|---|---|---|---|
| `kin_death_notice` | `estate_steward` | `personal` | `familia` | `letter` | `true`, `restricted`, `verbal` | 3/3/2 | Смерть родственника |
| `rivalry_notice` | `estate_steward` | `personal` | `familia` | `letter` | `partial`, `restricted`, `verbal` | 2/3/1 | Обида на наследование |

**Тексты:**

- `message.kin_death_notice.text` — «В доме траур. Семья потеряла
  близкого человека, и дела рода ждут решения. Я не стану писать
  больше, пока не получу твоего распоряжения.»
- `message.rivalry_notice.text` — «В доме неспокойно. Один из
  родственников считает, что его обошли при наследовании. Открыто он
  молчит, но слуги уже шепчутся. Я не знаю, стоит ли верить этим
  речам.»

**Почему управляющий, а не рассказчик:** всеведущий голос нарушал бы
информационную асимметрию. Управляющий видит траур и слышит слухи, но
не знает тайных мотивов; поэтому `rivalry_notice` — `truth: partial`,
а не утверждение обиды как факта.

**Род в тексте:** `kin_death_notice` намеренно гендерно-нейтрален.
`rivalry_notice` говорит «он», потому что текущий закон наследования
допускает к делу только мужчин; женские варианты — `TODO(engine)`
вместе с женским наследованием.

**Приёмка:**

- [ ] `kin_death_notice` не называет причину смерти, которой не знает.
- [ ] `rivalry_notice` не утверждает обиду как установленный факт.
- [ ] Оба письма можно прочитать и архивировать.
- [ ] Оба ID существуют, иначе `succession.py` молча пропускает
      уведомление.
- [ ] `sender` — `estate_steward`, а не вымышленный всеведущий автор.

