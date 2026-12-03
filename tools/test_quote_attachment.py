"""Regression for accidental spaces after opening quotation marks."""
from pathlib import Path
import wrap
M=wrap.Metrics(Path('build/w_metrics_release3.json'))
for text in ["I see. This is 'trouble'.", "He said 'stay here' again.",
             "'Wait!' she said.", "It's Tomyo's hut.", "James' room is empty.",
             "This is ('evidence').", "They called it ‘the star’."]:
    lines,_=wrap.pack(text,M,english_layout=True)
    assert ' '.join(wrap.page_text(lines).split())==text
    body=wrap.emit_page(lines)
    for prev in range(16):
        replay=wrap.simulate(body,M,prevh=prev<<4)
        assert not replay['errors'] and replay['records']<=wrap.MAX_RECORDS
for text in ["It's Tomyo's hut.", "James' room is empty."]:
    assert not any(t.get('opening_literal_quote') for t in wrap.encode(text,M))
for text in ["'trouble'", "He said 'wait'.", "‘the star’"]:
    assert sum(bool(t.get('opening_literal_quote')) for t in wrap.encode(text,M))==1
print('PASS: opening quotes stay with words; contractions/possessives unchanged;16 states replay clean.')

text="And what better way to attract tourists than with the treasure? 'Treasure-Hunting Tours on a Remote Island'!"
pages=wrap.paginate(text,M,english_layout=True,fill_lines=True)
assert len(pages)==2
assert wrap.page_text(pages[0][0]).strip().endswith("the treasure?")
assert wrap.page_text(pages[1][0]).strip().startswith("'Treasure-Hunting")
assert not wrap.page_text(pages[1][0]).strip().startswith("treasure?")
print("PASS: quoted title can start a page; preceding sentence fits completely.")
