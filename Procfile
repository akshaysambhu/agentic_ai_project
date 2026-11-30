web: python manage.py migrate --noinput || true; gunicorn --bind 0.0.0.0:$PORT --worker-class gthread --threads 10 --timeout 0 dj_ai_employee_main.wsgi:application
