# SayVoice • فارسی و Русский

ابزار محلی برای گویندگی ریلز با صدای خودتان. رابط در مرورگر همین کامپیوتر باز می‌شود. هیچ حساب کاربری یا کلید API لازم نیست. کد این پوشه شامل صدای شخصی، پروفایل آماده یا وزن مدل‌ها نیست. در این نسخه ویژگی‌های گوینده از یک ضبط کوتاه برای هر زبان استخراج می‌شود. آموزش مجدد وزن‌ها انجام نمی‌شود.

## راه‌اندازی ویندوز ۶۴ بیتی

1. [Python 3.12 x64](https://www.python.org/downloads/release/python-31210/) را با گزینهٔ Python Launcher نصب کنید. فایل ZIP را در یک مسیر کوتاه مثل `C:\SayVoice` استخراج کنید.
2. روی **Start-Windows.cmd** دوبار کلیک کنید. بار اول کتابخانه‌ها نصب می‌شوند. پنجرهٔ اجرا باز بماند. اگر مرورگر خودکار باز نشد، نشانی چاپ‌شده در پنجره را باز کنید. فایل HTML به تنهایی اجرا نمی‌شود.
3. زبان را انتخاب کنید. صدای خودتان را ضبط کنید یا WAV، M4A، OGG یا MP3 بدهید. در محیط آرام، با فاصلهٔ حدود یک وجب از میکروفون و با لحن واقعی ریلز حرف بزنید. ۷ تا ۹ ثانیه، تک‌نفره و بدون افکت یا موسیقی مناسب است. می‌توانید جملهٔ دیگری بخوانید.
4. به ضبط گوش کنید. اگر راضی بودید، تأیید مالکیت صدا و «ساخت پروفایل محلی» را بزنید. اولین بار فایل‌های مدل از Hugging Face دریافت می‌شوند. برای زبان دوم همین کار را تکرار کنید.
5. برای تست، متنی متفاوت از متن ضبط بنویسید. عددها و مخفف‌ها را با حروف بنویسید. در فارسی برای واژه‌های مبهم حرکت بگذارید. جمله‌های بلند را با نقطه یا خط جدید بشکنید. WAV برای تدوین و MP3 برای پیش‌نمایش مناسب است. قبل از تولید بعدی یا تغییر زبان فایل را ذخیره کنید.
6. برای توقف کامل در پنجرهٔ اجرا Ctrl+C بزنید. بستن تب به‌تنهایی برنامه را متوقف نمی‌کند.

مجموع وزن‌ها حدود ۵٫۴ گیگابایت برای هر دو زبان است. برای نصب و کش بهتر است ۱۵ گیگابایت فضای خالی و ۱۶ گیگابایت رم داشته باشید. نصب پیش‌فرض CPU است و تولید می‌تواند از مدت خود فایل طولانی‌تر شود. در صورت قطع دانلود دوباره تلاش کنید. اگر نصب ویندوز خطای DLL داد، نصب بودن Microsoft Visual C++ Redistributable x64 را بررسی کنید.

## ضبط پیشنهادی

- فارسی — سلام، من سیوان هستم. امروز می‌خوام یه نکته‌ی ساده رو بگم که خیلی‌ها موقع مسواک زدن بهش توجه نمی‌کنن.
- Русский — Привет, я Сейван. Сегодня я расскажу об одной простой вещи, которую многие упускают, когда чистят зубы.

برای مقایسه، یک بار آرام و یک بار پرانرژی ضبط کنید. در هر زبان یک پروفایل فعال است. جایگزینی پروفایل قبلی را بازنویسی می‌کند. نسخهٔ اصلی ضبط را نزد خود نگه دارید.

## حریم خصوصی

فایل‌های **speaker-fa.pt** و **speaker-ru.pt** در مسیر زیر ذخیره می‌شوند. این دو فایل اطلاعات حساس صوتی دارند و می‌توانند برای بازتولید صدا به کار بروند. آن‌ها را در گیت‌هاب یا پوشهٔ اشتراکی قرار ندهید. فایل پروفایل دیگران را در این مسیر کپی نکنید.

```text
%LOCALAPPDATA%\SayVoice
```

فایل WAV موقت پس از پردازش عادی پاک می‌شود. خروجی‌هایی که ذخیره کرده‌اید و فایل ورودی اصلی با دکمهٔ حذف پروفایل پاک نمی‌شوند. هر زبان را جداگانه حذف و برنامه را ببندید. برای پاک‌سازی کامل نصب محلی، پس از خروج، پوشهٔ بالا را با توجه به اینکه شامل هر دو پروفایل است حذف کنید. برنامه را روی اینترنت عمومی قرار ندهید. هنگام استفاده برای دیگران، مصنوعی بودن صدا را روشن کنید.

## Technical notes

Python 3.12, x64. To run manually in an isolated environment, install torch 2.6.0 and torchaudio 2.6.0 (CPU or matching CUDA wheels), then `python -m pip install -r requirements.txt` and `python app.py`. On Linux the default data directory is `~/SayVoice`. Set SAYVOICE_HOME to use a private path outside source control. The local service binds to a random port on 127.0.0.1. Audio quality checks cover duration, silence and clipping, not speaker identity or consent verification.

The engine uses one shared speaker encoder and audio decoder, switching T3 checkpoints between Russian and Persian. Weights are fetched at pinned revisions and SHA-256 checked before loading. See [Chatterbox](https://huggingface.co/ResembleAI/chatterbox) and [Chatterbox Persian Expressive](https://huggingface.co/ramin-mahmoodi/Chatterbox-Persian-Expressive) for upstream licenses, model cards and attribution. Model weights are not redistributed. The default Chatterbox watermark remains enabled. Run `python -m unittest -v` for offline checks. Check speech manually before publishing, especially medical terminology, emphasis and sentence endings. Generated voice similarity varies with the reference.
