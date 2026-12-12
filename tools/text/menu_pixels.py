"""Pixel hints for the single-row menu face. Each byte describes one scanline.

The baseline is row 4. Joining forms run through the edge of the tile,
while isolated shapes keep a bearing on both sides. Dots use dedicated
rows, even when both joining strokes are present.
"""
import unicodedata
from PIL import Image

from tools.text.pixel_grid import joining_edges

DIGITS = (
    '0000183c18000000', '0020301010101000', '0044443c04040400',
    '0054543c04040400', '000c10201c202000', '0010284444542800',
    '001820201c081000', '0044442828101000', '0010102828444400',
    '0038484838080800',
)
# Base outlines in isolated, final, initial and medial order.
OUTLINES = {
    'ا': ('1010101010', '202020201f'),
    'آ': ('1c28101010', '1c2820201f'),
    'ب': ('000042423c', '000044443b', '00000808f0', '00001010ff'),
    'ج': ('000038047c404038', '000038047f404038', '00003804f8', '00003804ff'),
    'د': ('0020100870', '002010087f'),
    'ر': ('00000808081060', '000010100f1060'),
    'س': ('000055554e4438', '000054544f4438', '00002a2afc', '00002a2aff'),
    'ص': ('00004c524e4438', '00004c524f4438', '00001c22fc', '00001c22ff'),
    'ط': ('20202c327c', '20202c327f', '20202c32fc', '20202c32ff'),
    'ع': ('001c203840403c', '001c221c23403c', '001c2020fc', '001c221cff'),
    'ف': ('00000c527c', '00000c527f', '00001c22fc', '00001c22ff'),
    'ق': ('00000c124e423c', '00000c124f423c', '00001c22fc', '00001c22ff'),
    'ک': ('040810483c', '040810483f', '04081008fc', '04081008ff'),
    'گ': ('0a14201078', '0a1420107f', '0a142010f8', '0a142010ff'),
    'ل': ('04040404444438', '08080808474438', '08080808f0', '10101010ff'),
    'م': ('00001c227e404040', '00001c227f404040', '00001c22dc', '00001c22dd'),
    'ن': ('0000004242423c', '00000044434438', '00000808f0', '00001010ff'),
    'و': ('00001c221e0438', '00001c221f0438'),
    'ه': ('0010284438', '00001c223f', '00102854f8', '00002854ff2810'),
    'ی': ('00000c504c423c', '0000004f484438', '00000808f0', '00001010ff'),
}
FAMILIES = {'پ':'ب', 'ت':'ب', 'ث':'ب', 'چ':'ج', 'ح':'ج', 'خ':'ج', 'ذ':'د',
            'ز':'ر', 'ژ':'ر', 'ش':'س', 'ض':'ص', 'ظ':'ط', 'غ':'ع'}
TOP = {'ت':2, 'ث':3, 'خ':1, 'ذ':1, 'ز':1, 'ژ':3, 'ش':3, 'ض':1, 'ظ':1,
       'غ':1, 'ف':1, 'ق':2, 'ن':1}
BOTTOM = {'ب':1, 'پ':3, 'ج':1, 'چ':3}


def hinted_ink(char):
    base = unicodedata.normalize('NFKC', char)
    left, right = joining_edges(char)
    if base in '۰۱۲۳۴۵۶۷۸۹':
        data = DIGITS[int(base)]
    elif base in FAMILIES or base in OUTLINES:
        data = OUTLINES[FAMILIES.get(base, base)][left * 2 + right]
    else:
        return None
    rows = bytearray.fromhex(data).ljust(8, b'\0')
    if base in TOP:
        shift = int(base in 'زژذضشظفق' or left and base in 'نتث')
        rows[0] |= (0, 0x10, 0x28, 0x54)[TOP[base]] >> shift
    if base in BOTTOM or (base == 'ی' and left):
        count = BOTTOM.get(base, 2)
        shift = int(left or base in 'جچ')
        rows[6] |= (0, 0x10, 0x28, 0x54)[count] >> shift
    image = Image.frombytes('1', (8, 8), bytes(rows)).convert('L')
    x0, _, x1, _ = image.getbbox()
    return image.crop((x0, 0, x1, 8))
