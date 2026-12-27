"""The directed opening is assembled from its original pieces and the notes."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import config
import venus_context as context
import venus_turn_writing as writing
import venus_voice as voice


def test_directed_opening_uses_notes_without_form_lengths():
    _, characters = context.load_characters(config.story_paths()['worldbuilding'])
    who = next(who for who, sheet in characters.items()
               if not context._gathers(sheet) and (sheet.get('turn_writing') or {}).get('voice'))
    sheet = characters[who]
    mood = next(iter(sheet['moods']))
    system = context.assemble_context('resident.system', resident_id=who, mood=mood)
    opening = context.assemble_context('resident.opening', resident_id=who, mood=mood, card={})
    turn = writing.opening_turn({'name': who}, sheet, system.blocks, opening.blocks, {})
    turn.notes = {'how_they_feel': 'FEELING', 'what_drives_them': 'DRIVE', 'writing_guidance': ['GUIDANCE']}
    form = writing.opening_form(turn, system.verbatim, opening.blocks, voice.boxes(sheet, 'opening', {}), {})[1]['content']
    assert form.index('What you take for granted') < form.index('Writing as')
    assert form.index('FEELING') < form.index('Before you answer')
    assert 'DRIVE' in form and 'GUIDANCE' in form
    assert sheet['turn_writing']['voice'] in form
    assert 'A paragraph.' not in form
    assert 'If a comparison sharpens' not in form and 'Say it plainly this turn' not in form
    assert 'A paragraph.' in opening.verbatim


def test_saved_opening_fixture():
    import json
    fixture = next((ROOT.parent / 'venusian-currents' / 'fixtures' / 'turn-writing' / 'opening').glob('*.json'))
    data = json.loads(fixture.read_text(encoding='utf-8'))
    _, characters = context.load_characters(config.story_paths()['worldbuilding'])
    sheet, who, mood, card = characters[data['who']], data['who'], data['mood'], data['card']
    for table, changes in data['sheet_changes'].items():
        sheet[table].update(changes)
    system = context.assemble_context('resident.system', resident_id=who, mood=mood)
    opening = context.assemble_context('resident.opening', resident_id=who, mood=mood, card=card)
    turn = writing.opening_turn({'name': data['name']}, sheet, system.blocks, opening.blocks, card)
    turn.notes = {'how_they_feel': '(feels)', 'what_drives_them': '(drives)', 'writing_guidance': ['(note)']}
    form = writing.opening_form(turn, system.verbatim.strip(), opening.blocks, voice.boxes(sheet, 'opening', card), card)
    actual = '\n\n'.join(f'===== {m["role"]} =====\n{m["content"]}' for m in form) + '\n'
    assert ((sheet.get('turn_writing') or {}).get('voice') or (sheet.get('personality') or {}).get('voice')) in actual
    assert '(feels)' in actual and '(drives)' in actual and '(note)' in actual
    assert 'A paragraph.' not in actual
