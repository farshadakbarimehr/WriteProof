# WriteProof

> Writing correction and feedback for language learners — structured errors, scores, and explanations in seconds

## دانلود نسخه‌های آماده

- [نسخه macOS (.dmg)](https://github.com/farshadakbarimehr/WriteProof/releases/latest/download/WriteProof-macOS.dmg)
- [نسخه ویندوز (.exe)](https://github.com/farshadakbarimehr/WriteProof/releases/latest/download/WriteProof-Windows.exe)

برای دانلود مستقیم، صفحه کامل [انتشارها و نسخه‌های آماده](https://github.com/farshadakbarimehr/WriteProof/releases) را ببینید. بدون نصب Python یا دانلود سورس پروژه می‌توانید این نسخه‌ها را اجرا کنید.

سامانه تجاری و آماده بهره‌برداری برای تحلیل متن فارسی و انگلیسی، تشخیص خطاهای زبانی، امتیازدهی ساخت‌یافته و ارائه بازخورد متناسب با یادگیرنده یا مدرس.

## English Description

WriteProof is a commercial-ready writing analysis platform for Persian and English text. It detects grammar, spelling, vocabulary, structure, and coherence issues, provides structured scores and explanations, supports automatic text correction, exports real Word and PDF documents, and keeps a recoverable local archive.

### English Features

- Grammar, spelling, vocabulary, structure, and coherence analysis
- Persian and English feedback for students and teachers
- Structured section scores and an overall score
- Responsive bilingual interface
- Automatic text correction with copy and export actions
- Real `.docx` and `.pdf` output
- Persistent local archive with recovery
- OpenAI and GapGPT-compatible API providers
- Desktop settings for provider, model, language, and API key
- Local Vazirmatn font with no CDN dependency
- Docker and native desktop support

### Ownership

Copyright belongs to Farshad Akbari Mehr. Personal and commercial use is permitted under the repository license, provided the license remains unchanged and the original copyright notice, attribution links, and [LICENSE](./LICENSE) are preserved.

## وضعیت مالکیت

حق نشر این نرم‌افزار متعلق به **فرشاد اکبری مهر** است. هر شخص یا سازمان می‌تواند برای استفاده شخصی یا تجاری از نرم‌افزار استفاده، آن را توسعه و بازتوزیع کند، به شرط آنکه مجوز اصلی تغییر نکند و نام، سال، نشان حق نشر و لینک‌های رسمی مالک حفظ شوند. اطلاعات سازنده در [famhub.ir](https://famhub.ir) و [صفحه درباره من](https://famhub.ir/about-me) و شروط کامل در [LICENSE](./LICENSE) آمده است.

## امکانات

- تحلیل خطاهای دستور زبان، املا، واژگان، ساختار و انسجام
- بازخورد فارسی یا انگلیسی برای یادگیرنده و مدرس
- امتیازهای تفکیکی و امتیاز کل با منطق خالص و قابل تست
- رابط دو‌زبانه فارسی/انگلیسی و واکنش‌گرا
- چیدمان دسکتاپ فشرده بدون اسکرول صفحه و اسکرول داخلی محدود به نتایج طولانی
- اصلاح خودکار متن و کپی نتیجه یا متن تصحیح‌شده
- خروجی Word واقعی `.docx` و PDF واقعی با فونت فارسی
- خروجی PDF واقعی و دیالوگ ذخیره بومی در نسخه دسکتاپ
- آرشیو پایدار متن‌ها، تحلیل‌ها و اصلاحات با امکان بازیابی
- انتخاب مدل از منو یا ورود شناسه سفارشی
- اتصال به OpenAI و GapGPT با API سازگار
- صفحه تنظیمات برای ارائه‌دهنده، مدل، زبان و کلید LLM
- فونت محلی Vazirmatn؛ بدون وابستگی CDN
- احراز هویت API با `X-API-Key`؛ در نسخه دسکتاپ از نشست محلی HttpOnly محدود به همان اجرا استفاده می‌شود
- محدودیت ۳۰ فراخوانی مدل در ساعت برای هر کلید
- اعتبارسنجی سخت‌گیرانه ورودی و خروجی مدل
- شناسه همبستگی، هدر نسخه API و پاسخ خطای یکپارچه
- هش SHA-256 برای submission و ذخیره محلی متن‌های آرشیوشده برای بازیابی
- مستندات OpenAPI 3.1 و Swagger خودکار
- استقرار با Docker و محیط اجرایی کاربر غیرمجاز به root

## معماری

```text
Client -> FastAPI (/v1/correct) -> Analyzer -> LLMProvider -> LLM API
       |                         |
       |                         +-> Scorer (pure)
       |                         +-> Formatter (pure)
       +-------------------------> DB (text hash + reviewed excerpts)
```

مرزها مطابق SOLID طراحی شده‌اند:

- `analyzer.py`: فقط تشخیص خطا و اعتبارسنجی JSON
- `scorer.py`: فقط محاسبات خالص امتیاز
- `formatter.py`: فقط تولید خروجی خالص
- `llm_client.py`: فقط ارتباط مدل، زمان انتظار و محدودیت نرخ
- `routes.py`: هماهنگی وابستگی‌ها و جریان HTTP

## پیش‌نیازها

- Docker Desktop و Docker Compose، یا Python 3.11 به بالا
- یک کلید API از سرویس مدل سازگار با OpenAI
- کلید مدیریتی تصادفی با دست‌کم ۴۰ کاراکتر

## آماده‌سازی انتشار گیت‌هاب

- فایل `.env` واقعی را به مخزن اضافه نکنید؛ فقط `.env.example` باید منتشر شود.
- پوشه‌های `.venv/`، `.venv-build/`، `build/`، `dist/`، `.pytest_cache/` و فایل‌های SQLite محلی منتشر نشوند.
- خروجی‌های آماده macOS یا Windows فقط پس از امضا و بررسی پلتفرم هدف منتشر شوند.
- کلیدهای ارائه‌دهنده با رمز Fernet و شناسه دستگاه در پوشه داده کاربر نگهداری می‌شوند. کلید در `.app`، `.exe`، SQLite یا فایل‌های قابل‌کپی برنامه ذخیره نمی‌شود؛ کپی نصب به Mac یا PC دیگر یا حفظ نسخه از app-data روی دستگاه دیگر کلید را قابل استفاده نمی‌سازد.
- نام، سال، مجوز و لینک‌های مالک در تمام نسخه‌ها حفظ شوند.

## شروع سریع با Docker

۱. فایل نمونه تنظیمات را کپی کنید:

```bash
cp .env.example .env
```

۲. مقداردهی امن را انجام دهید. می‌توانید کلید مدیریتی با دستور زیر بسازید:

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(32))"
```

مقدار `ADMIN_API_KEY` در `.env` را جایگزین کنید. برنامه با کلید مدیریتی کوتاه‌تر از ۴۰ کاراکتر اجرا نمی‌شود. `LLM_API_KEY` اختیاری است و می‌تواند پس از اجرا در صفحه تنظیمات ثبت شود.

۳. سرویس را اجرا کنید:

```bash
docker compose up
```

۴. سلامت سرویس:

```bash
curl http://localhost:8000/v1/health
```

نمونه درخواست اصلاح متن:

```bash
curl -X POST http://localhost:8000/v1/correct \
  -H "Content-Type: application/json" \
  -H "X-API-Key: $ADMIN_API_KEY" \
  -d '{
    "text": "He go to school yesterday.",
    "language": "en",
    "native_language": "fa",
    "mode": "student"
  }'
```

رابط تحلیل در `http://localhost:8000`، تنظیمات در `/settings` و راهنمای تعاملی در `/docs` در دسترس است.

## اجرای محلی با Python 3.11+

```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn backend.main:app --reload
```

تنظیم `--reload` فقط برای توسعه است. در محیط تولید مقدار `ENV=prod` و بدون CORS باقی بماند.

## پیکربندی

| متغیر | الزامی | توضیح |
|---|---:|---|
| `ENV` | خیر | یکی از `dev`، `test` یا `prod`؛ پیش‌فرض امن `prod` |
| `ADMIN_API_KEY` | بله | کلید دسترسی با حداقل ۴۰ کاراکتر |
| `LLM_API_KEY` | خیر | کلید fallback وقتی تنظیمات SQLite کلید مدل ندارد |
| `LLM_BASE_URL` | خیر | آدرس پایه سازگار با OpenAI |
| `LLM_MODEL` | خیر | نام مدل fallback برای سازگاری؛ مدل فعال از SQLite خوانده می‌شود |
| `DATABASE_URL` | خیر | آدرس SQLAlchemy؛ پیش‌فرض SQLite در `data/writing_feedback.db` |

## مستندات API

- OpenAPI 3.1: `/openapi.json`
- Swagger UI: `/docs`
- نسخه API: `1.0.0`
- همه پاسخ‌ها هدر `API-Version: 1.0.0` دارند.
- مسیرهای `/v1/settings` نیز به `X-API-Key` نیاز دارند.

### تنظیمات برنامه

صفحه `/settings` مقادیر زیر را در ردیف واحد جدول `app_settings` ذخیره می‌کند:

- `llm_provider`: `gapgpt` پیش‌فرض
- `llm_api_key`: فقط در SQLite؛ API تنها چهار کاراکتر پایانی را ماسک‌شده برمی‌گرداند
- `llm_model`: `gpt-4o` پیش‌فرض یا یک شناسه سفارشی
- `llm_base_url`: پیش‌فرض قابل ویرایش
- `ui_language`: `en` یا `fa`
- `native_language`: زبان توضیحات مدل

انتخاب GapGPT آدرس `https://api.gapgpt.ir/v1` و انتخاب OpenAI آدرس `https://api.openai.com/v1` را پر می‌کند. فهرست GapGPT شامل مدل‌های GPT، Claude، Gemini، DeepSeek و مدل‌های اختصاصی اعلام‌شده است؛ شناسه سفارشی نیز پذیرفته می‌شود.

`GET /v1/settings` تنظیمات ماسک‌شده را می‌خواند، `PUT /v1/settings` آن‌ها را ذخیره می‌کند و `POST /v1/settings/test` اتصال کوتاه را بررسی می‌کند.

### `GET /v1/health`

بدون احراز هویت:

```json
{"status":"ok","version":"1.0.0"}
```

### `POST /v1/correct`

نیازمند `X-API-Key`:

```json
{
  "text": "He go to school yesterday.",
  "language": "en",
  "native_language": "fa",
  "mode": "student"
}
```

پاسخ شامل آرایه `errors`، `scores`، `feedback` و `correlation_id` است.

### `POST /v1/correct-text`

متن کامل را بدون تغییر مفهوم و با حفظ ساختار پاراگراف اصلاح می‌کند:

```json
{"text":"He go to school yesterday.","language":"en"}
```

پاسخ شامل `corrected_text` و `correlation_id` است. این فراخوانی از همان ارائه‌دهنده و مدل تنظیم‌شده در `/v1/settings` استفاده می‌کند.

### `POST /v1/export/docx`

ورودی `{"corrected_text":"..."}` را به یک فایل Word واقعی تبدیل و برای دانلود بازمی‌گرداند.

### `POST /v1/export/pdf`

متن را با font محلی Vazirmatn، شکل‌دهی فارسی/عربی و جهت مناسب جمله‌های ترکیبی به PDF واقعی تبدیل می‌کند.

در نسخه دسکتاپ، PDF و DOCX به pywebview منتقل می‌شوند و دکمه خروجی دیالوگ ذخیره فایل بومی سیستم‌عامل را باز می‌کند. در مرورگر عادی، فایل مستقیماً دانلود می‌شود.

### آرشیو

- `GET /v1/archive`: فهرست تحلیل‌ها و اصلاحات قبلی
- `GET /v1/archive/{id}`: متن، نتیجه تحلیل و متن تصحیح‌شده کامل

صفحه `/archive` هر دو نوع رکورد را نمایش می‌دهد و با دکمه «بازیابی در ویرایشگر» همه مقادیر را به صفحه تحلیل بازمی‌گرداند.

### `POST /v1/batch`

تا ۱۰ متن در یک درخواست. ساختار:

```json
{
  "texts": ["first text", "second text"],
  "language": "en",
  "native_language": "fa",
  "mode": "student"
}
```

### خطاها

ساختار یکپارچه:

```json
{
  "error_code": "correction_unavailable",
  "message": "The correction service is temporarily unavailable",
  "correlation_id": "5b1cfd6c-b0e9-4c7f-9ce2-cc7db76c2e70"
}
```

جزئیات داخلی، مسیر فایل، بدنه کامل درخواست مدل و stack trace به مشتری بازگردانده نمی‌شود. هنگام بروز خطا از `correlation_id` برای بررسی لاگ استفاده کنید.

## امنیت

- احراز هویت پیش‌فرض بسته برای همه مسیرهای اصلاح و پردازش
- در دسکتاپ، launcher یک token تصادفی فقط در همان پروسه می‌سازد و یک cookie با `HttpOnly` و `SameSite=Strict` پس از redirect اولیه تنظیم می‌کند
- رد شروع برنامه در نبود رازها یا کلید نامعتبر
- حذف کاراکترهای کنترلی خطرناک و محدودیت ۳۰۰۰ کاراکتری
- hardened prompt و یک تلاش مجدد برای JSON نامعتبر
- کنترل دقیق کلیدهای خروجی JSON و طول همه فیلدها
- محدودیت نرخ درون‌حافظه‌ای token bucket؛ برای چند replica از Redis مشترک استفاده کنید
- فقط در `ENV=dev`، مبدأ CORS برابر `http://localhost:3000`
- هدرهای `nosniff`، `DENY`، `Referrer-Policy` و `Permissions-Policy`
- شکست بسته در خطای مدل: پاسخ `503` بدون نمایش اطلاعات داخلی
- عدم پشتیبانی از آپلود فایل در نسخه MVP
- جدول submission فقط هش متن را نگه می‌دارد؛ جدول archive جداگانه متن موردنیاز بازیابی را به‌صورت محلی نگهداری می‌کند
- کلید LLM دسکتاپ در SQLite ذخیره نمی‌شود؛ در فایل رمزگذاری‌شده app-data نگهداری، ماسک‌شده به API بازمی‌گردد و هرگز لاگ نمی‌شود
- تنظیمات پایگاه‌داده بر تنظیمات LLM محیط مقدم‌اند؛ `LLM_API_KEY` فقط fallback است

برای گزارش خصوصی آسیب‌پذیری، [SECURITY.md](./SECURITY.md) را مطالعه کنید.

## حریم خصوصی

برای قابلیت آرشیو، متن کامل و متن تصحیح‌شده تحلیل‌ها در SQLite محلی ذخیره می‌شوند تا پس از بستن و بازکردن برنامه بازیابی شوند. برای حفظ حریم خصوصی، فایل دیتابیس باید در دسترسی کاربر اجراکننده باقی بماند و پشتیبان آن محافظت شود. هش متن در مدل قبلی همچنان برای گزارش submission نگهداری می‌شود. کلید LLM نیز به‌صورت کامل در SQLite محلی قرار می‌گیرد.

## رابط دو‌زبانه و فونت

انتخاب زبان رابط در صفحه تنظیمات بلافاصله اعمال می‌شود. فارسی دارای `dir="rtl"`، `lang="fa"`، فاصله خطوط `1.8` و `letter-spacing: 0` است؛ انگلیسی به LTR بازمی‌گردد.

Vazirmatn Variable به‌صورت محلی در `frontend/fonts/` قرار دارد و بدون CDN در نسخه دسکتاپ نیز کار می‌کند. مجوز OFL فونت در `frontend/fonts/OFL.txt` است. در مرورگر می‌توان بارگذاری آن را با `document.fonts.check('16px "Vazirmatn"')` بررسی کرد.

## تست و کنترل کیفیت

```bash
pytest -q
python -m py_compile backend/main.py backend/config.py backend/api/routes.py \
  backend/services/*.py backend/db/*.py backend/schemas/*.py
```

تست‌ها سرویس مدل را mock می‌کنند و به سرویس پولی یا اینترنت نیاز ندارند.

## Desktop Builds

نسخه دسکتاپ مستلزم نصب Python نیست و برای کاربر نهایی در قالب یک خروجی مستقل ارائه می‌شود. ساخت اجرایی باید روی سیستم‌عامل مقصد انجام شود.

### Windows

1. دستور `packaging\build_win.bat` را اجرا کنید.
2. خروجی: `dist\WriteProof.exe`
3. فایل `.exe` را در هر مکان دلخواه کپی و با دوبار کلیک اجرا کنید.

### macOS

1. فقط روی یک مک، دستور `packaging/build_mac.sh` را اجرا کنید.
2. خروجی: `dist/WriteProof.app`
3. فایل `.app` را با دوبار کلیک اجرا کنید.

ساخت `.app` برای macOS از طریق Docker پشتیبانی نمی‌شود و باید روی macOS انجام شود. فایل‌های اجرایی باید برای هر معماری پردازنده مقصد جداگانه ساخته یا توسط فرایند امضای Apple ترکیب شوند.

### اجرای اول

در اجرای اول، برنامه فایل تنظیمات محلی را در مسیر زیر می‌سازد:

- Windows: `%APPDATA%\WriteProof\.env`
- macOS: `~/Library/Application Support/WriteProof/.env`

`ADMIN_API_KEY` به‌صورت خودکار و تصادفی در این فایل ساخته می‌شود؛ کاربر نباید آن را وارد یا کپی کند. launcher یک نشست HttpOnly و محدود به همان اجرای پنجره دسکتاپ ایجاد می‌کند تا صفحه داخلی بدون نمایش کلید مدیر کار کند. کلید LLM و تنظیمات مدل را مستقیماً در صفحه `/settings` وارد کنید.

پایگاه‌داده، تنظیمات و گزارش در پوشه دادهٔ کاربر ذخیره می‌شوند و هیچ چیزی در bundle نصب‌شده نوشته نمی‌شود. کلید LLM در فایل رمزگذاری‌شده دستگاهی app-data و کلید مدیر خودکارشده در `.env` کاربر ذخیره می‌شوند؛ هیچ کلید واقعی داخل بسته‌بندی درج نمی‌شود.

### کنترل امنیت بسته

- Windows و macOS هر دو بدون پنجره terminal اجرا می‌شوند.
- پورت داخلی به‌صورت پویا انتخاب می‌شود.
- پس از بسته‌شدن پنجره، Uvicorn دریافت سیگنال پایان داده و thread داخلی متوقف می‌شود.
- فایل منبع `.py` به‌عنوان داده داخل bundle قرار نمی‌گیرد؛ PyInstaller کد را در archive bytecode قرار می‌دهد.
- برای انتشار macOS، امضای Developer ID و notarization مطابق سیاست Apple به‌طور جداگانه لازم است.

### اجرای launcher از سورس

```bash
python desktop/launcher.py
```

این حالت نیز پنجره pywebview را باز می‌کند. خروجی بدون تنظیم کلید، عمداً یک پنجره راهنمای پیکربندی نمایش می‌دهد و سرویس تحلیل را بالا نمی‌آورد.

## عملیات تولید

- SQLite برای نمونه کوچک مناسب است؛ برای بار بالا PostgreSQL و migration مستقل با Alembic توصیه می‌شود.
- محدودکننده درون‌حافظه‌ای بین پردازه‌ها مشترک نیست؛ در مقیاس چند پردازه از محدودکننده مشترک استفاده کنید.
- برنامه را پشت reverse proxy دارای TLS اجرا کنید.
- مدیر کلیدها باید در secret manager تغییر، چرخش و ابطال شوند.
- لاگ‌ها باید در سامانه مرکزی با دسترسی محدود و دوره نگه‌داری مشخص ثبت شوند.



## مالکیت و مجوز وابستگی‌ها

حق نشر و مالکیت اصلی کد، طراحی و مستندات متعلق به فرشاد اکبری مهر است. استفاده و توسعه شخصی/سازمانی مجاز است، مشروط به حفظ بدون تغییر [LICENSE](./LICENSE)، نام مالک و لینک‌های رسمی در نسخه‌ها و مشتقات. وابستگی‌ها و فونت Vazirmatn همچنان طبق مجوز سازندگان خودشان منتشر شده‌اند.

