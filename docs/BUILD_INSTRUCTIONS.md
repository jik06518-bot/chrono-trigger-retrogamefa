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

برای ساخت نمونه، Asar 1.91، Pillow و python-bidi را نصب کنید. مسیر JSON ترجمه و ROM یا ZIP را به‌صورت مطلق بدهید.

```sh
python3 -m pip install -r tools/requirements-prototype.txt
make bootstrap
make prototype ROM='/path/Chrono Trigger (USA).zip' \
  TRANSLATION='/path/chrono-trigger-fa-final.json' \
  ASAR='/path/to/asar'
```

خروجی پیش‌فرض `build/prototype/` است. برای ساخت دوباره از `PROTOTYPE_DIR` با مسیر تازه استفاده کنید. اگر فونت در مسیر پیش‌فرض نصب نشده، `FA_FONT` را روی Noto Sans Arabic Bold تنظیم کنید. برای بازتولید بایت‌به‌بایت، نسخه‌ها و هش فونت در DEPENDENCIES.md ثبت شده‌اند.

پچ BPS را روی فایل SFC اصلی USA 1.0 بدون سربرگ اعمال کنید. ZIP را ابتدا باز کنید. خروجی جدید را به شبیه‌ساز بدهید. ROM ساخته‌شده، JSON ورودی و متن کامل انگلیسی محلی‌اند.
