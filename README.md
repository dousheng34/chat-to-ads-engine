# Chat-to-Ads Engine

Превращает реальные диалоги из **Meta WhatsApp Business Agent** в аудитории и креативы для **Meta Advantage+** рекламы.

Движок ловит входящие сообщения WhatsApp через вебхук, складывает их в SQLite,
а потом `analyze.py` собирает готовый промпт, который вы вставляете в **Meta AI**
для получения портретов покупателей, описания аудитории и заголовков объявлений.

---

## Что нужно заранее

- Аккаунт **Meta Developer** (developers.facebook.com)
- Тестовый номер **WhatsApp** в разделе WhatsApp → API Setup
- Python 3.11+
- [ngrok](https://ngrok.com/) (бесплатно) — чтобы Meta достучалась до вашего ноутбука

---

## Шаг 1. Установка

```bash
# распакуйте проект и зайдите в папку
cd chat2ads

# (по желанию) виртуальное окружение
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

# зависимости
pip install -r requirements.txt

# токен вебхука
cp .env.example .env            # Windows: copy .env.example .env
```

В файле `.env` уже задан `VERIFY_TOKEN=chat2ads123`. Можете оставить как есть.

---

## Шаг 2. Запуск сервера

```bash
uvicorn main:app --reload --port 8000
```

Проверка в браузере: откройте
`http://localhost:8000/webhook?hub.mode=subscribe&hub.verify_token=chat2ads123&hub.challenge=123`
— должно вернуться `123`.

---

## Шаг 3. Туннель через ngrok

В **новом** окне терминала:

```bash
ngrok http 8000
```

Скопируйте HTTPS-адрес вида `https://xxxx-xx-xx.ngrok-free.app`.

---

## Шаг 4. Настройка вебхука в Meta

1. Зайдите в **Meta Developer Dashboard** → ваше приложение → **WhatsApp → Configuration**.
2. В разделе **Webhook** нажмите **Edit**:
   - **Callback URL:** `https://xxxx.ngrok-free.app/webhook`
   - **Verify token:** `chat2ads123`
3. Нажмите **Verify and Save** — Meta вызовет ваш `GET /webhook` и должна показать ✅.
4. В **Webhook fields** подпишитесь на поле **messages**.

---

## Шаг 5. Тест с тестовым номером WhatsApp

1. В разделе **WhatsApp → API Setup** добавьте свой личный номер в **To**.
2. Отправьте тестовое сообщение или напишите на тестовый номер из своего WhatsApp.
3. В терминале с `uvicorn` вы увидите строку вида:
   ```
   [msg] 7700xxxxxxx: Привет, сколько стоит доставка?
   ```
4. Проверьте, что сохранилось:
   - `http://localhost:8000/export?limit=50` — последние сообщения в JSON
   - `http://localhost:8000/stats` — всего и сегодня

---

## Шаг 6. Анализ диалогов

Когда накопится несколько реальных сообщений:

```bash
python analyze.py
```

Скрипт выведет готовый блок текста. **Скопируйте его целиком и вставьте в Meta AI**
(чат Meta AI в WhatsApp или Instagram). В ответ получите строгий JSON:

```json
{
  "avatars": ["..."],
  "advantage_audience": "...",
  "headlines": ["...", "...", "..."],
  "objections": ["..."]
}
```

- Поле `advantage_audience` вставьте в Meta Advantage+ → **«Describe Your Audience»**.
- `headlines` используйте как заголовки объявлений в Instagram.

Параметры: `python analyze.py --limit 50 --url http://localhost:8000`

---

## Эндпоинты

| Метод | Путь                  | Назначение                                  |
|-------|-----------------------|---------------------------------------------|
| GET   | `/webhook`            | Верификация вебхука Meta                    |
| POST  | `/webhook`            | Приём сообщений WhatsApp                     |
| GET   | `/export?limit=50`    | Последние N сообщений в JSON                 |
| GET   | `/stats`              | Всего сообщений и сколько за сегодня         |

---

## Деплой на Render.com (чтобы не держать ноутбук включённым)

1. Залейте папку в GitHub-репозиторий.
2. На render.com → **New → Web Service** → подключите репозиторий.
3. Render сам подхватит `Dockerfile`. Либо без Docker:
   - **Build:** `pip install -r requirements.txt`
   - **Start:** `uvicorn main:app --host 0.0.0.0 --port $PORT`
4. В **Environment** добавьте `VERIFY_TOKEN=chat2ads123`.
5. Используйте выданный Render URL `https://your-app.onrender.com/webhook` вместо ngrok.

---

## Запуск в Docker (локально)

```bash
docker build -t chat2ads .
docker run -p 8000:8000 --env-file .env chat2ads
```

---

## Важно

- Внешние AI-API не используются. Анализ делается копипастом в Meta AI.
- База — обычный файл `chats.db` рядом с `main.py`.
- На бесплатном ngrok адрес меняется при каждом перезапуске — тогда обновите Callback URL в Meta.
