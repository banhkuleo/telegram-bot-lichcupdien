FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1     PYTHONUNBUFFERED=1     TZ=Asia/Ho_Chi_Minh
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt     && useradd --uid 10001 --create-home bot

COPY bot.py setup_helper.py *.json ./
USER bot
CMD ["python", "bot.py"]
