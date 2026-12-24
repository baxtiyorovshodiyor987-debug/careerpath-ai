# Tavsiya algoritmi

## Qanday ishlaydi

Foydalanuvchi haqida uch xil dalil yig'iladi, har birining o'z noaniqligi bor:

| Dalil | Qayerdan | Kasbning qaysi ma'lumoti bilan solishtiriladi | Vazn |
|---|---|---|---|
| Qiziqish (RIASEC, 6 tur) | 12-21 savollik moslashuvchan test (`interests.py`) | O*NET rasmiy qiziqish kodi | 0.45 |
| Qobiliyat (8 o'lchov) | mantiq testi, baholar, gadjet, ilovalar (`sources.py`) | kerakli daraja, bizning taxminimiz | 0.30 |
| Ko'nikma | CV matni, uz/ru/en (`skills.py`) | kasb ko'nikmalari ro'yxati | 0.25 |

- **Moslik (0-100)**: uch solishtirishning vaznli yig'indisi. Dalil kam bo'lsa vazni ham kichrayadi, shuning uchun bo'sh profilda hamma kasb 50 bo'ladi. Vaznlar o'lchanmagan, tanlangan taxmin.
- **Oraliq va ishonch**: noaniq narsalarning hammasi (javoblar, vaznlar +-30%, kasb ma'lumoti) 300 marta tasodifan o'zgartiriladi. Oraliq moslikning 10-90% chegarasi; ishonch kasb shu urinishlarning nechtasida birinchi beshlikka kirganini bildiradi. Bu **kasbda muvaffaqiyat ehtimoli emas**.
- **Test**: har javobdan keyin eng ko'p yangi ma'lumot beradigan savol tanlanadi. Har turda 2 ta teskari savol bor, "hammasiga rozi" bo'lish natijani buzmaydi. Zid javoblarga kamroq ishoniladi.
- Eski dalil vaqt o'tishi bilan kamroq hisobga olinadi. CV matni va test javoblari saqlanmaydi, faqat natijasi.

## Ma'lumotlar

- `data/professions_v2.json`, 73 kasb. `onet_code`, `holland`, `job_zone` O*NET OnLine saytidan 2026-12-24 da olindi. Ba'zi kasblarga aniq mos O*NET kasbi yo'q, eng yaqini olindi (AI/ML muhandisi: Data Scientists; Mahsulot menejeri va Sport menejeri: Project Management Specialists; Mobil dasturchi: Software Developers).
- `ideal_vector`, `required_skills`, `learn_months` **bizning taxminimiz**. Mutaxassislar ko'rib chiqishi kerak.
- Maosh faqat oldingi 23 kasbda bor (taxminiy). Yangi 50 kasbda bo'sh va "ma'lumot yo'q" deb ko'rsatiladi.
- `data/interest_items.json`: 30 savolni o'zimiz yozdik, O*NET Interest Profiler nusxasi emas. Haqiqiy odamlarda hali tekshirilmagan.

This product includes information from [O*NET OnLine](https://www.onetonline.org/) by the U.S. Department of Labor, Employment and Training Administration (USDOL/ETA), used under the [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) license. O*NET® is a trademark of USDOL/ETA. We have selected, translated and combined this information with our own estimates; USDOL/ETA has not approved, endorsed, or tested these modifications.

## Sinov

`python manage.py evaluate_engine --people 400` (`--only persona|calibrated|other|careless` bilan qismlarga bo'linadi).

Bu **sun'iy odamlar**: matematika to'g'ri ishlashini ko'rsatadi, haqiqiy odamlardagi aniqlikni emas. Har bir odam bitta kasbdan katta shovqin bilan yaratiladi, algoritm o'sha kasbni topishi kerak.

| 400 kishi | 1-o'rinda | birinchi 5 talikda |
|---|---|---|
| Eski formula (faqat qobiliyat) | 21% | 58% |
| Yangi, faqat qobiliyat | 19% | 55% |
| Yangi, faqat qiziqish | 16% | 55% |
| Yangi, qiziqish + qobiliyat | 36% | 74% |
| ... qobiliyat ma'lumoti juda yomon bo'lsa | 25% | 63% |
| ... + kasbini almashtirayotgan odam CV'si | 48% | 80% |
| ... + shu sohadagi odam CV'si | 49% | 85% |

- Yutuq yangi dalillardan keladi; faqat qobiliyat bo'yicha yangi formula eskisidan yaxshi emas.
- Aytilgan ishonch haqiqatga yaqin: bizning formula to'g'ri bo'lsa 67% deganda 62%, moslik nazariyasi boshqacha bo'lsa 67% deganda 82%.
- Tasodifiy bosishning yarmi (53%) aniqlanadi. Faqat 1 va 5 bosadigan halol odamlarning 31% ida ham xato shubha chiqadi, ularda ishonch pasayadi, natija yo'qolmaydi.

## Faqat haqiqiy foydalanuvchilar bilan hal bo'ladi

Savollar haqiqatan RIASEC ni o'lchaydimi; vaznlar qanday bo'lishi kerak; tavsiya foydali tuyuladimi; o'zbek, rus va ingliz tilida natija bir xilmi; yosh va katta odamda farq bormi. Buning uchun 30-50 kishilik sinov kerak.
