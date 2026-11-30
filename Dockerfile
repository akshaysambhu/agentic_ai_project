FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

COPY requirements.txt /app/
RUN pip install --no-cache-dir -r requirements.txt

COPY . /app/

RUN python manage.py collectstatic --noinput

EXPOSE 8000

CMD ["sh", "-c", "python manage.py migrate --noinput || true; gunicorn --bind 0.0.0.0:${PORT:-8000} --worker-class gthread --threads 10 --timeout 0 dj_ai_employee_main.wsgi:application"]
