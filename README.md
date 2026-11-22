# CoolBreeze AC — AI Employee Order & Support Portal

A Django-based web application with an AI customer support chat interface for managing AC orders and refunds.

## Features
- **User Authentication**: Secure login/logout with customized authentication backend.
- **Orders Portal**: View customer orders, statuses, tracking details, and refund histories.
- **Interactive Support Chat**: Support agent interface with responsive UI and event-driven messaging.
- **Environment Management**: Configuration powered by `python-decouple` and `.env`.
- **Database**: MySQL integration via PyMySQL.

## Tech Stack
- Python 3.12+
- Django 6.1
- MySQL / PyMySQL
- Bootstrap 5
- python-decouple

## Setup & Running
1. Clone the repository:
   ```bash
   git clone <repo-url>
   cd agentic_ai
   ```
2. Set up virtual environment and install dependencies:
   ```bash
   python -m venv venv
   .\venv\Scripts\activate
   pip install -r requirement.txt
   ```
3. Configure `.env` file:
   ```env
   SECRET_KEY=your_secret_key
   DEBUG=True
   DB_NAME=dj_ai_employee_db
   DB_USER=root
   DB_PASSWORD=your_password
   DB_HOST=127.0.0.1
   DB_PORT=3306
   ```
4. Run migrations and start server:
   ```bash
   python manage.py migrate
   python manage.py runserver
   ```
