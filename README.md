# MailLens

**MailLens** — сервис интеллектуальной классификации электронных писем (`.eml`) на основе **semantic embeddings** с поддержкой динамических категорий и класса **“Not Defined”**.

Проект решает задачу автоматической сортировки корпоративной почты **без переобучения модели при добавлении новых категорий**.

---

## 🚀 Что делает MailLens

* Классифицирует реальные `.eml` письма
* Работает с **произвольно заданными категориями**
* Не требует обучения под каждый класс
* Поддерживает многоязычные письма
* Корректно обрабатывает неопределённые случаи
* Предоставляет REST API и Web UI

---

## 🧠 Как это работает (коротко)

1. Парсим `.eml` (subject + body)
2. Очищаем и нормализуем текст
3. Переводим письмо и категории в embeddings
4. Сравниваем через **cosine similarity**
5. Выбираем лучшую категорию
6. Если score < threshold → `Not Defined`

---

## ✨ Почему embedding-based подход

* категории **динамические**
* zero-shot / few-shot классификация
* нет зависимости от размеченного датасета
* легко масштабируется
* подходит для enterprise и RAG-сценариев

---

## 🧱 Архитектура

* **Backend**: FastAPI
* **ML**: embedding-based classifier
* **Frontend**: Web UI (загрузка `.eml`)
* **Deployment**: Docker

Stateless, масштабируемо, готово к интеграции.

---

## 📦 Запуск

### Локально

```bash
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000 --loop asyncio
и перейти по http://0.0.0.0:8000/
```

### Docker

```bash
docker pull sm0og/maillens:latest
docker run --gpus all -p 8000:8000 sm0og/maillens:latest
и перейти по http://0.0.0.0:8000/
```

```bash
Что бы собрать нужен токен Hugging Face
export DOCKER_BUILDKIT=1
export HF_TOKEN=hf_XXXXXXXXXXXXXXXXX
docker build --secret id=hf_token,env=HF_TOKEN -t maillens:latest .
```

---

## 📥 Пример ответа API

```json
{
  "filename": "invoice.eml",
  "best_label": "Finance",
  "score": 0.64,
  "not_defined": false
}
```

---

## 🎯 Применения

* корпоративная почта
* helpdesk / support
* маршрутизация писем
* фильтрация финансовых сообщений
* preprocessing для RAG

---

## 👥 Команда

Проект разработан в рамках хакатона / проектной практики.

---

💡 **MailLens** показывает, как семантическая классификация может заменить жёсткие правила и фиксированные модели в реальных почтовых потоках.

