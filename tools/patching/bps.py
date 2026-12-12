"""Write a BPS patch using source reads, literals and repeated target bytes."""

import struct
import zlib


def number(value):
    encoded = bytearray()
    while value >= 128:
        encoded.append(value & 127)
        value = (value >> 7) - 1
    encoded.append(value | 128)
    return encoded


def encode(source, target):
    output = bytearray(b"BPS1")
    for value in (len(source), len(target), 0):
        output.extend(number(value))
    index = target_copy = 0
    shared_size = min(len(source), len(target))

    def action(kind, size):
        output.extend(number(((size - 1) << 2) | kind))

    while index < len(target):
        end = index
        if index < shared_size and target[index] == source[index]:
            while end < shared_size and target[end] == source[end]:
                end += 1
            action(0, end - index)
        elif index and target[index] == target[index - 1]:
            while end < len(target) and target[end] == target[index - 1]:
                end += 1
            action(3, end - index)
            delta = index - 1 - target_copy
            output.extend(number((abs(delta) << 1) | (delta < 0)))
            target_copy = end - 1
        else:
            end += 1
            while end < len(target):
                if end < shared_size and target[end] == source[end]:
                    break
                if target[end] == target[end - 1]:
                    break
                end += 1
            action(1, end - index)
            output.extend(target[index:end])
        index = end
    for data in (source, target, output):
        output.extend(struct.pack("<I", zlib.crc32(data)))
    return output
