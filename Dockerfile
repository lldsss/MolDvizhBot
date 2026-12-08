FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    BOT_DB_PATH=/app/data/db.sqlite3

WORKDIR /app

COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt \
    && python -m pip check

COPY main.py .
COPY bot/ ./bot/
COPY database/ ./database/
COPY telegram_catalog/ ./telegram_catalog/
RUN python -c "import main"

CMD ["python", "main.py"]
