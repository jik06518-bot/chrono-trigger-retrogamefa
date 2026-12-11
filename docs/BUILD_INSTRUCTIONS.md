# اجرای ابزارهای فعلی

Python 3.10 یا جدیدتر، Git و GNU Make لازم‌اند. از ریشهٔ مخزن اجرا کنید.

```sh
make verify-rom ROM='/absolute/path/Chrono Trigger (USA).zip'
make bootstrap
make extract ROM='/absolute/path/Chrono Trigger (USA).zip'
```

خروجی پیش‌فرض در `extracted/snes/chrono-trigger-dialogue-fa.txt` است. برای اجرای دوباره، خروجی تازه‌ای با `OUTPUT` مشخص کنید. ابزار از رونویسی فایل موجود جلوگیری می‌کند. نسخهٔ ۵۱۲ بایت سربرگ‌دار هنگام خواندن عادی‌سازی می‌شود و فایل ورودی فقط خوانده می‌شود.

برای ترجمه، شناسه و متن انگلیسی را ثابت نگه دارید و ترجمه را در `FA:` وارد کنید. کدهای داخل آکولاد را حفظ کنید. ساخت BPS پس از تکمیل فاز درج متن و نمونهٔ قابل‌بازی اضافه می‌شود.
