"""Fit translated event pages without moving a choice or a timed pause."""
from collections import Counter
import re

from tools.text.persian import UnsupportedText, encode_dialogue, tags

SOFT = ('line break', 'linebreak+0')
LINE = re.compile(r'\{(line break|linebreak\+0)\}')
PAGE = re.compile(r'\{((?:instant full|full|page) break(?:\+3)?|pause linebreak(?:\+3)?)\}')
# Physical controller keys and the password puzzle retain their button symbols.
TERMS = {'سلام! حوصله‌م خیلی سر رفته بود.': 'سلام! حوصله‌م سر رفته بود.',
         'حتماً باید یه کم از این سوپ بخوری!': 'حتماً از این سوپ بچش!',
         'Chrono Trigger': 'کرونو تریگر', 'XR-RX': 'ایکس‌آر ـ آرایکس',
         'ویتامین C': 'ویتامین ث', 'Zabie': 'زابی', 'ZABIE': 'زابی'}


def controls_match(source, translation):
    a, b = tags(source), tags(translation)
    # A name may have moved across a soft wrap in the Persian sentence.
    return (Counter(a) == Counter(b) and
            [x for x in a if x not in SOFT] == [x for x in b if x not in SOFT])


def fit_page(page, font, choice):
    def fits(text):
        try:
            encode_dialogue(text, font)
            return True
        except UnsupportedText as error:
            if str(error) != 'line exceeds the dialogue box':
                raise
            return False

    parts = LINE.split(page)
    lines = [line.strip() for line in parts[::2]]
    breaks = parts[1::2]
    if not all(map(fits, lines)):
        # Keep the original number of rows when possible. Never move a
        # delay, an empty line or a selectable option to another row.
        for i, line in enumerate(lines):
            if fits(line):
                continue
            words = re.findall(r'(?:\{[^}]+\}|[^\s{}])+', line)
            split = next((k for k in range(len(words)-1, 0, -1)
                          if fits(' '.join(words[:k]))), None)
            if split is None:
                raise UnsupportedText('word exceeds the dialogue box')
            head, tail = ' '.join(words[:split]), ' '.join(words[split:])
            if not choice and i+1 < len(lines) and lines[i+1] and '{delay' not in tail:
                lines[i], lines[i+1] = head, tail + ' ' + lines[i+1]
            elif not choice and len(lines) < 4:
                lines[i] = head
                lines.insert(i+1, tail)
                breaks.insert(i, breaks[-1] if breaks else 'linebreak+0')
            else:
                raise UnsupportedText('needs manual line fit')
    return lines[0] + ''.join('{' + tag + '}' + line for tag, line in zip(breaks, lines[1:], strict=True))


def event_text(text, font, choice):
    for word, localized in TERMS.items():
        text = text.replace(word, localized)
    parts = PAGE.split(text)
    for i in range(0, len(parts), 2):
        parts[i] = fit_page(parts[i], font, choice)
    return ''.join('{' + s + '}' if i % 2 else s for i, s in enumerate(parts))


def install_variables(rom, font, names):
    """Build 256 fixed 32-byte records for the native substring reader."""
    from bidi.algorithm import get_display
    from tools.text.persian import RESERVED, shape
    for index in range(256):
        chars = get_display(shape(names.get(index, 'آیتم')), base_dir='R')[::-1]
        compact = sum(font.bitmap(c)[0] for c in chars) > RESERVED[0x1F]
        if len(chars) > 15 or sum(font.bitmap(c, compact=compact)[0] for c in chars) > RESERVED[0x1F]:
            raise ValueError(f'item slot too wide at {index:02X}')
        start = 0x5EA000 + 32 * index
        data = bytes([len(chars)]) + b''.join(bytes([1 + compact, font.index(c)]) for c in chars)
        rom[start:start + len(data)] = data
    rom[0x5EC000:0x5EC00A] = bytes(font.index(c) for c in '۰۱۲۳۴۵۶۷۸۹')
