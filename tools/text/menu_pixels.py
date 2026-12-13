"""Pixel hints for the single-row menu face. Each byte describes one scanline.

The baseline is row 4. Joining forms run through the edge of the tile,
while isolated shapes keep a bearing on both sides. Dots use dedicated
rows, even when both joining strokes are present.
"""
import unicodedata
from PIL import Image

from tools.text.pixel_grid import joining_edges

DIGITS = (
    '0000102810000000', '0040202020202000', '0044243820202000',
    '0054547840404000', '001820483c202000', '0010284444443800',
    '001820201c081000', '0044442828101000', '0010102828444400',
    '003844443c040400',
)
# Two-cell labels in consecutive status rows. An empty last scanline
# keeps dots and descenders separate from the next row at native scale.
STATUS = {
    #             0    1    2    3    4    5    6    7
    'سطح': '0400 0400 65AA 166A FFFC 8000 7000 0000',
    'جان': '2200 0200 021C 8A02 89FC 8800 7008 0000',
    'مانا': '8480 8080 8486 8489 FCF7 0000 0000 0000',
}
# Base outlines in isolated, final, initial and medial order.
OUTLINES = {
    'ا': ('1010101010', '202020201f'),
    'آ': ('1c28101010', '1c2820201f'),
    'ب': ('000042423c', '000044443b', '00000808f0', '00001010ff'),
    'ج': ('000038044840403c', '000038047f40403c', '00003804f8', '00003804ff'),
    'د': ('0000201078', '000020107f'),
    'ر': ('00000808081060', '000010100f1060'),
    'س': ('000055554e4438', '000054544f4438', '00002a2afc', '00002a2aff'),
    'ص': ('00004c524e4438', '00004c524f4438', '00001c22fc', '00001c22ff'),
    'ط': ('20202c327c', '20202c327f', '20202c32fc', '20202c32ff'),
    'ع': ('001c203840403c', '001c221c23403c', '001c2020fc', '001c221cff'),
    'ف': ('00000c527c', '00000c527f', '00001c22fc', '00001c22ff'),
    'ق': ('00000c124e423c', '00000c124f423c', '00001c22fc', '00001c22ff'),
    'ک': ('040810483c', '040810483f', '020c1008fc', '020c1008ff'),
    'گ': ('0a14205078', '0a1420507f', '0a142010f8', '0a142010ff'),
    'ل': ('04040404444438', '08080808474438', '08080808f0', '10101010ff'),
    'م': ('00001c227e4040', '00001c227f4040', '00001c22dc', '00001c22dd'),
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
    if base in 'جچ' and not left:
        # Keep a clear row above and below the dots inside the bowl.
        rows[:] = bytes((0, 0x38, 0x04, 0x7E if right else 0x7C,
                         0x81 if right else 0x80,
                         0x90 if base == 'ج' else 0xAA, 0x80, 0x7C))
    elif base in 'حخ' and not left:
        rows[4] = 0x7F if right else 0x7C
    if base in TOP:
        shift = int(base in 'زژذضشظفق' or left and base in 'نتث')
        rows[0] |= (0, 0x10, 0x28, 0x54)[TOP[base]] >> shift
    if base in 'بپ' or (base in 'جچی' and left):
        count = BOTTOM.get(base, 2)
        shift = int(left or base in 'جچ')
        rows[6] |= (0, 0x10, 0x28, 0x54)[count] >> shift
    image = Image.frombytes('1', (8, 8), bytes(rows)).convert('L')
    x0, _, x1, _ = image.getbbox()
    return image.crop((x0, 0, x1, 8))
