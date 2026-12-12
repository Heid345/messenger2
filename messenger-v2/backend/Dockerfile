FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1

# непривилегированный пользователь (non-root)
RUN groupadd -r -g 10001 app && useradd -r -u 10001 -g app -s /usr/sbin/nologin app

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY --chown=app:app app.py .

USER app
EXPOSE 5000
CMD ["gunicorn", "-b", "0.0.0.0:5000", "-w", "2", "--worker-tmp-dir", "/tmp", \
     "--access-logfile", "-", "--error-logfile", "-", "app:app"]
