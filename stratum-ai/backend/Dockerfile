FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app app
RUN mkdir /app/data && chown -R 10001 /app
USER 10001
ENV STRATUM_DB=/app/data/stratum.sqlite3
CMD ["uvicorn","app.main:app","--host","0.0.0.0","--port","8000"]
