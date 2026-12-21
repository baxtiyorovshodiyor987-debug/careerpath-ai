# CareerPath AI (MVP)

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate          # 20 ta kasb avtomatik yuklanadi
python manage.py seed_demo        # 3 demo talaba (parol: demo12345)
python manage.py createsuperuser
python manage.py runserver        # http://127.0.0.1:8000  admin: /admin
python manage.py test
```

API: `POST /api/auth/register|login|telegram/`, `GET|PUT /api/users/me/`, `GET /api/professions/`,
`POST /api/predict/ {"vector":[8,9,9,2,4],"semester":2}`, `GET /api/records/`, `GET /api/roadmaps/me/`.

LLM: `.env.example` dagi `LLM_API_KEY` bo'sh bo'lsa shablon yo'l xaritasi ishlaydi (bepul). Kalit qo'yilsa,
natija `RoadmapCache`da saqlanadi va bir xil profil uchun LLM qayta chaqirilmaydi.

Deploy (Render/Railway/VPS): `.env.example` bo'yicha o'zgaruvchilarni qo'ying,
build: `pip install -r requirements.txt && python manage.py collectstatic --noinput && python manage.py migrate`,
start: `gunicorn config.wsgi`. Telegram: @BotFather → /newapp → HTTPS URL.
