FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY app.py .

ENV APP_MODE=server
EXPOSE 5000

CMD ["python3", "app.py"]
