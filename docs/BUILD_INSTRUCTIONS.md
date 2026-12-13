# اجرای ابزارهای فعلی

Python 3.10 یا جدیدتر، Git و GNU Make لازم‌اند. از ریشهٔ مخزن اجرا کنید.

```sh
make verify-rom ROM='/absolute/path/Chrono Trigger (USA).zip'
make bootstrap
make extract ROM='/absolute/path/Chrono Trigger (USA).zip'
```

خروجی پیش‌فرض در `extracted/snes/chrono-trigger-dialogue-fa.txt` است. برای اجرای دوباره، خروجی تازه‌ای با `OUTPUT` مشخص کنید. ابزار از رونویسی فایل موجود جلوگیری می‌کند. نسخهٔ ۵۱۲ بایت سربرگ‌دار هنگام خواندن عادی‌سازی می‌شود و فایل ورودی فقط خوانده می‌شود.

برای ترجمه، شناسه و متن انگلیسی را ثابت نگه دارید و ترجمه را در `FA:` وارد کنید. کدهای داخل آکولاد را حفظ کنید.

## پچ اولیهٔ فارسی

برای ساخت نمونه، Asar 1.91، Pillow با پشتیبانی RAQM و python-bidi را نصب کنید. مسیر JSON ترجمه و ROM یا ZIP را به‌صورت مطلق بدهید.

```sh
python3 -m pip install -r tools/requirements-prototype.txt
make bootstrap
make font-sources
make prototype ROM='/path/Chrono Trigger (USA).zip' \
  TRANSLATION='/path/chrono-trigger-fa-final.json' \
  ASAR='/path/to/asar'
```

خروجی پیش‌فرض `build/prototype/` است. برای ساخت دوباره از `PROTOTYPE_DIR` با مسیر تازه استفاده کنید. دستور `make font-sources` شش فونت را از کامیت‌های مشخص دریافت می‌کند و SHA-256 آن‌ها را می‌سنجد. برای مسیرهای محلی می‌توانید `DIALOGUE_FONT`، `FA_FONT`، `ARAD_FONT`، `UNIXEL_FONT`، `ROOYIN_FONT` و `SAMIM_FONT` را تنظیم کنید.

پچ BPS را روی فایل SFC اصلی USA 1.0 بدون سربرگ اعمال کنید. ZIP را ابتدا باز کنید. خروجی جدید را به شبیه‌ساز بدهید. ROM ساخته‌شده، JSON ورودی و متن کامل انگلیسی محلی‌اند.

در صفحهٔ نام‌گذاری، با کلیدهای جهت حرف را انتخاب کنید. A آن را اضافه می‌کند، B آخرین حرف را پاک می‌کند و Start نام را تأیید می‌کند. کلید کف‌خط در ردیف چهارم فاصله وارد می‌کند. ظرفیت اصلی بازی پنج نویسه است.

## کنترل پچ نسخهٔ کامل برگه

پس از ساخت، پچ را با Floating IPS روی فایل تمیز اعمال کنید. برای بررسی مستقل، مسیر خروجی اعمال پچ را به `audit-events` بدهید. این آزمون به نسخهٔ کامل برگه نیاز دارد و برای ساخت محدود به یک نقشه طراحی نشده است.

```sh
python3 -m unittest discover -s tests
flips --apply build/prototype/chrono-trigger-fa-prototype.bps "/path/Chrono Trigger (USA).sfc" build/applied.sfc
cmp build/applied.sfc build/prototype/chrono-trigger-fa-test.sfc
make audit-events ROM='/path/Chrono Trigger (USA).sfc' PATCHED=build/applied.sfc \
  TRANSLATION='/path/chrono-trigger-fa-final.json'
```

ابزار آدرس‌های رویداد ۵۱۲ مکان را بررسی می‌کند. در برنامه‌های منتقل‌شده فقط تغییر آدرس جدول متن و شماره‌گذاری مجدد شناسه‌های متن را مجاز می‌داند. تغییر تعداد یا ترتیب فرمان‌ها، آرگومان‌های انتخاب و مسیرهای شرطی موجب خطا می‌شود. درستی معنای جمله‌ها و نمایش هنگام اجرا همچنان نیاز به بازبینی دارد.
