# CareerPath AI (MVP)

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate          # 73 ta kasb avtomatik yuklanadi
python manage.py seed_demo        # 3 demo talaba, 12 reyting ishtirokchisi, 4 kompaniya (parol: demo12345)
python manage.py createsuperuser
python manage.py runserver        # http://127.0.0.1:8000  admin: /admin
python manage.py test
```

Ilova: `webapp/index.html` (`/` manzilida, eski panel `/panel/` da). Bosh algoritm Python'da; `webapp/engine.js` uning
nusxasi va faqat serversiz namuna uchun: `python manage.py build_app careerpath.html` bitta mustaqil HTML fayl yasaydi.
Python algoritmi o'zgarsa, `engine.js` ham o'zgarishi kerak, `prediction/test_webapp.py` ikkalasini solishtiradi (node kerak).

API (Token auth):
- `POST /api/auth/register|login|telegram|guest/`, `GET|PATCH /api/users/me/` (`visible_to_companies` = kompaniyalarga rozilik)
- `POST /api/interest-test/ {"answers":{"R1":4},"lang":"uz|ru|en"}` moslashuvchan qiziqishlar testi: keyingi savolni qaytaradi, hech narsa saqlamaydi
- `GET /api/sources/` savollar va manbalar; `POST /api/sources/<riasec|iq|cv|grades|fitness|apps>/ {"consent":true,"data":...}`; `DELETE` = rozilikni qaytarib olish
  - `riasec`: `{"R1":4,...}` (kamida 12 javob); `cv`: `{"text":"..."}` yoki tuzatilgan `{"skills":["python"]}`
- `GET /api/profile/` 8 o'lchovli profil, qiziqish kodi, ma'lumot to'liqligi, kasblar (moslik, oraliq, ishonch), boshqa sohalardan tavsiya
- `GET /api/professions/<id>/card/` nega mos, yetishmayotgan ko'nikmalar, daromad, muddat, reyting, yo'l xaritasi
- `GET /api/offers/next/`, `POST /api/offers/<id>/apply/` targetlangan e'lon (bir marta ko'rsatiladi)
- Kompaniya (admin tasdiqlagan): `GET|POST /api/company/offers/`, `GET /api/company/candidates/?category=IT`
- `POST /api/predict/ {"vector":[8 ta son],"interests":[6 ta son],"skills":[...]}` akkauntsiz hisob (oxirgi ikkitasi ixtiyoriy)

Algoritm, ma'lumot manbalari va sinov natijalari: [docs/ENGINE.md](docs/ENGINE.md)

LLM: `.env.example` dagi `LLM_API_KEY` bo'sh bo'lsa shablon yo'l xaritasi ishlaydi (bepul). Kalit qo'yilsa,
natija `RoadmapCache`da saqlanadi va bir xil profil uchun LLM qayta chaqirilmaydi.

Deploy (Render/Railway/VPS): `.env.example` bo'yicha o'zgaruvchilarni qo'ying,
build: `pip install -r requirements.txt && python manage.py collectstatic --noinput && python manage.py migrate`,
start: `gunicorn config.wsgi`. Telegram: @BotFather → /newapp → HTTPS URL.
