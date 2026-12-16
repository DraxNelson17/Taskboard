# TaskBoard — Flask + PostgreSQL

```bash
docker compose up -d
python -m venv .venv
pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:5000.

Configuration: `DATABASE_URL` and `SECRET_KEY` environment variables. Set a strong secret in production. Add CSRF protection, run behind HTTPS with Gunicorn, and use Alembic for migrations before production deployment.