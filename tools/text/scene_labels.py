"""Persian labels for the verified USA overworld and epoch maps."""

from bidi.algorithm import get_display

from tools.text.persian import NAME_WIDTH, NAMES, TOKEN, shape

# Indexes of the native $C6:F400 table, including reserved and blank entries.
LABELS = (
    '', 'عمارت شهردار', 'خانه', 'خانهٔ {crono}', 'خانهٔ {lucca}', 'خانهٔ گاب',
    'مهمان‌خانهٔ تروس', 'ایستگاه حلزون', 'آسایش ابدی', 'دماغهٔ موج‌شکن', 'میدان لیندا',
    'بازار', 'مهمان‌خانهٔ پور', 'باجهٔ بلیت', 'جنگل گاردیا', 'قلعهٔ گاردیا',
    'پل زنان', 'کلبهٔ ملکیور', 'ویرانه‌های جنگل', 'غار هکران', 'زیارتگاه فیونا',
    'دماغهٔ غربی', 'دژ خورشید', 'آرامگاه قهرمان', 'درهٔ تروس', 'کلیسای جامع',
    'جنگل نفرین‌شده', 'کوه‌های دنادورو', 'خانهٔ تاتا', 'ویلای فیونا', 'بیابان فرورفته',
    'غار جادو', 'مخفیگاه {magus}', 'قلعهٔ آزی', '', 'خانهٔ بزرگ ده', 'ویرانه‌های شمالی', '',
    'گنبد بنگور', 'گنبد تران', 'آزمایشگاه ۱۶', 'گنبد آریس', 'آزمایشگاه ۳۲', 'گنبد پروتو',
    'کارخانه', 'ورودی فاضلاب', 'گنبد نگهبان', 'قلهٔ مرگ', 'گنبد جنو', 'کاخ خورشید',
    'دهکدهٔ ربات‌ها', 'کوه‌های اسرارآمیز', 'کلبهٔ یوکا', 'کلبهٔ رئیس', 'محل گردهمایی',
    'هزارتوی جنگل', 'مخفیگاه خزندگان', 'شکارگاه', 'آشیانهٔ داکتیل', 'مخفیگاه تیرانو',
    'کوه نغمه‌خوان', 'غار', 'انهاسا', 'کاجار', 'پرندهٔ سیاه', 'دژ شمالی', 'غار ترا',
    'کاخ زیل', 'کاخ اقیانوس', 'آخرین دهکده', 'دماغهٔ شمالی', 'اسکلت بیرونی', '', '',
    'کافه', 'میدان مدینا', 'فال سیاه', 'دماغهٔ گرداب', 'راه آسمان', 'پل زمینی',
    'چادر {ayla}', 'ویرانه‌های لاروبا', 'ویرانهٔ مخفیگاه', 'میدان عمومی',
    'مهمان‌خانهٔ مدینا', 'مهمان‌خانهٔ کوراس', 'مهمان‌خانهٔ تروس', 'مهمان‌خانهٔ دورینو',
    'مهمان‌خانهٔ پور', 'مهمان‌خانهٔ کوراس', 'چنگال غول', *([''] * 15),
    '۱۰۰۰ میلادی', '۶۰۰ میلادی', '۲۳۰۰ میلادی', '۶۵۰۰۰۰۰۰ پیش از میلاد',
    '۱۲۰۰۰ پیش از میلاد', '؟؟؟؟؟؟',
)


def scene_label(text, font):
    if not text:
        return b'\0'
    pieces = TOKEN.split(text)
    logical = ''.join(chr(0xE000 + NAMES[piece]) if i % 2 else piece
                      for i, piece in enumerate(pieces))
    visual = get_display(shape(logical), base_dir='R')
    compact = False
    for compact in (False, True):
        width = sum(NAME_WIDTH if 0xE013 <= ord(char) <= 0xE020 else font.bitmap(char, compact=compact)[0]
                    for char in visual)
        if width <= 128:
            break
    else:
        raise ValueError(f'overworld label exceeds its sprite width: {text}')
    prefix = (2, 0xFF) if compact else (1,)
    result = bytearray()
    for char in visual:
        if 0xE013 <= ord(char) <= 0xE020:
            result.extend((ord(char) - 0xE000, 2, 0xFD))
        else:
            result.extend((*prefix, font.index(char)))
    result.append(0)
    return result


def install_scene_labels(rom, font):
    start = 0x5F0800
    cursor = start + 2 * len(LABELS)
    pointers = bytearray()
    for text in LABELS:
        encoded = scene_label(text, font)
        pointers.extend((cursor & 0xFFFF).to_bytes(2, 'little'))
        rom[cursor:cursor + len(encoded)] = encoded
        cursor += len(encoded)
    rom[start:start + len(pointers)] = pointers
    expected = bytes.fromhex('A200F48E0D02A9C68D0F02')
    for address in (0x02567A, 0x0269A0):
        if rom[address:address + len(expected)] != expected:
            raise ValueError(f'unexpected map label pointer at {address:06X}')
        rom[address + 1:address + 3] = (start & 0xFFFF).to_bytes(2, 'little')
        rom[address + 7] = start >> 16
    if rom[0x0269BF:0x0269C1] != b'\xA9\x0C':
        raise ValueError('unexpected earlier-era map label step count')
    rom[0x0269C0] = 0x40
    return sum(bool(label) for label in LABELS)
