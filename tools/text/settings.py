"""Text-window tables for the options help and save-slot era labels."""

from bidi.algorithm import get_display

from tools.text.persian import encode_menu, shape

SETTINGS = (
    'صدای استریو', 'حالت نبرد', 'حافظهٔ نشانگر منو', 'حافظهٔ نشانگر نبرد',
    'حافظهٔ نشانگر مهارت و آیتم', 'سرعت نبرد', 'رنگ کادرها', 'نوار نبرد',
    'چیدمان دکمه‌ها', 'راهنمای مهارت و آیتم', 'سرعت نوار نبرد', 'سرعت پیام نبرد',
    'نه', 'بله', *'۱۲۳۴۵۶۷۸', 'استاندارد', 'دلخواه', 'انتظار', 'فعال',
    'خاموش', 'روشن', 'نه', 'بله', '', 'خاموش', *'۱۲۳۴۵۶۷۸', 'روشن', 'خاموش', *'۱۲۳۴۵۶۷۸',
)
ERAS = ('؟؟؟', 'زمان حال', 'قرون وسطی', 'آینده', 'پیش از تاریخ', 'عصر تاریک', 'فال سیاه', 'پایان زمان')


def install_settings(rom, font):
    for address, labels in ((0x5F2000, SETTINGS), (0x5F3000, ERAS)):
        table = bytearray()
        cursor = address + 2 * len(labels)
        for text in labels:
            width = sum(font.bitmap(char)[0] for char in get_display(shape(text), base_dir='R'))
            encoded = encode_menu((text,), font, right_edge=min(208, width), left_edge=0)
            table.extend((cursor & 0xFFFF).to_bytes(2, 'little'))
            rom[cursor:cursor + len(encoded)] = encoded
            cursor += len(encoded)
        rom[address:address + len(table)] = table

    for address, expected in (
        (0x02F94F, 0xFF), (0x02F959, 0xFE), (0x02F95A, 0xD3),
        (0x02D3DB, 0xFF), (0x02D3D5, 0x96), (0x02D3D6, 0xD3),
    ):
        if rom[address] != expected:
            raise ValueError(f'unexpected settings text pointer at {address:06X}')
    rom[0x02F94F] = 0x5F
    rom[0x02F959:0x02F95B] = b'\x00\x20'
    rom[0x02D3DB] = 0x5F
    rom[0x02D3D5:0x02D3D7] = b'\x00\x30'
