"""Encode tagged English menu labels and derive spacing from measured glyphs."""
from collections import defaultdict
import re

import wrap

TAG = 0x8140
FIRST = 0x8140
ROW81_SIZE = 0x58
ROW82_FIRST = 0x824F
ROW82_SIZE = 0x4C


def table(metrics):
    packed = bytearray(ROW81_SIZE + ROW82_SIZE)
    for index, code in enumerate([*range(FIRST, FIRST + ROW81_SIZE),
                                   *range(ROW82_FIRST, ROW82_FIRST + ROW82_SIZE)]):
        glyph = metrics.pair(code)
        if code == TAG:
            packed[index] = 0x33
        elif glyph and glyph['ink']:
            p = max(0, glyph['R'] - 3)
            q = max(0, 6 - glyph['L'])
            assert p < 16 and q < 16
            packed[index] = (p << 4) | q
    return bytes(packed)


def pq(code, packed):
    if FIRST <= code < FIRST + ROW81_SIZE:
        return packed[code - FIRST]
    if ROW82_FIRST <= code < ROW82_FIRST + ROW82_SIZE:
        return packed[ROW81_SIZE + code - ROW82_FIRST]
    return 0


def codes(label, metrics):
    result = [TAG]
    for char in label:
        tokens = wrap.encode(char, metrics)
        if len(tokens) != 1:
            raise ValueError('Choice character is not a single native glyph')
        result.append(tokens[0]['code'])
    return result


def positions(values, metrics):
    """Replay the native post-glyph advance and272px wrap threshold."""
    widths = table(metrics)
    x = y = 0
    result = []
    for index, code in enumerate(values):
        result.append((x, y))
        following = pq(values[index + 1], widths) if index + 1 < len(values) else 0x33
        x += 0 if index == 0 else (pq(code, widths) >> 4) + (following & 15)
        if x >= 272:
            x = 0
            y += 1
    return result


def layout(label, metrics):
    """Move whole words to continuation rows using invisible native spacing."""
    values = codes(label, metrics)
    source = [None, *range(len(label))]
    for word in re.finditer(r'\S+', label):
        for attempt in range(50):
            pos = positions(values, metrics)
            indices = [i for i, offset in enumerate(source)
                       if offset is not None and word.start() <= offset < word.end()]
            if len({pos[i][1] for i in indices}) == 1:
                break
            if word.start() == 0:
                raise ValueError('A choice word exceeds the native line width')
            first = indices[0]
            values.insert(first, TAG)
            source.insert(first, None)
        else:
            raise ValueError('Cannot place a complete choice word on one line')
    if len(values) > 128:
        raise ValueError('Word-aware choice exceeds the native256-byte string buffer')
    return values, source, positions(values, metrics)


def encode(label, metrics):
    values = layout(label, metrics)[0] if metrics.meta.get('word_aware_choices') else codes(label, metrics)
    widths = table(metrics)
    if any(not pq(code, widths) for code in values):
        raise ValueError('Choice contains an unmeasured proportional glyph')
    if len(values) > 128:
        raise ValueError('Choice exceeds the native 256-byte string buffer')
    return b''.join(code.to_bytes(2, 'big') for code in values)


def audit(labels, rows, metrics):
    widths = table(metrics)
    result, menu_records = [], defaultdict(int)
    for key, text in labels.items():
        row = rows[key]
        word_aware = metrics.meta.get('word_aware_choices', False)
        if word_aware:
            values, source, placed = layout(text, metrics)
        else:
            values = codes(text, metrics)
            source = [None, *range(len(text))]
            placed = positions(values, metrics)
        encode(text, metrics)
        visible = sum(code != TAG for code in values)
        menu_records[(row['path'], row['choice_block'])] += visible if word_aware else len(values)
        last_by_line = {}
        right = 0
        for index, code in enumerate(values):
            x, line = placed[index]
            glyph = metrics.pair(code)
            if index and glyph and glyph['ink']:
                last = last_by_line.get(line)
                if last and x + glyph['L'] <= last:
                    raise ValueError('Choice glyph overlap: ' + key)
                last = x + glyph['R']
                last_by_line[line] = last
                right = max(right, last)
        assert ''.join(text[i] for i in source if i is not None) == text
        result.append(dict(id=key, text=text, ink_right=right, glyph_records=len(values),
                           visible_records=visible, lines=1+max(p[1] for p in placed),
                           native_wrap_required=max(p[1] for p in placed)>0))
    return dict(entries=result, maximum_menu_records=max(menu_records.values()),
                menus_over_192=[dict(path=path, block=block, records=count)
                                for (path, block), count in menu_records.items() if count > 192])
