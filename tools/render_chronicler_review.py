"""Render saved Chronicler prompt/reply pairs as a self-contained review page.

Usage: python tools/render_chronicler_review.py --episode-dir PATH --output PATH
The source files are read verbatim and are never modified.
"""
from __future__ import annotations

import argparse
import html
import json
from pathlib import Path


def make_review(episode_dir: Path) -> str:
    cases = [
        ("Inkblob — episode record and historical arc", "Full rehearsal · resident record pass",
         "chronicler/chronicler-record-resident-inkblob-prompt.txt", "chronicler/chronicler-record-resident-inkblob-reply.json",
         "Write this episode's record and any historical arc edits as JSON."),
        ("Cat — episode record and historical arc", "Full rehearsal · resident record pass",
         "chronicler/chronicler-record-resident-cat-prompt.txt", "chronicler/chronicler-record-resident-cat-reply.json",
         "Write this episode's record and any historical arc edits as JSON."),
        ("Octopus — episode record and historical arc", "Full rehearsal · resident record pass",
         "chronicler/chronicler-record-resident-octopus-prompt.txt", "chronicler/chronicler-record-resident-octopus-reply.json",
         "Write this episode's record and any historical arc edits as JSON."),
        ("Axolotl — episode record and historical arc", "Full rehearsal · resident record pass",
         "chronicler/chronicler-record-resident-axolotl-prompt.txt", "chronicler/chronicler-record-resident-axolotl-reply.json",
         "Write this episode's record and any historical arc edits as JSON."),
        ("World — episode record and historical arc", "Full rehearsal · world record pass",
         "chronicler/chronicler-record-world-prompt.txt", "chronicler/chronicler-record-world-reply.json",
         "Write this episode's record and any historical arc edits as JSON."),
        ("Inkblob — knowledge and growth", "Full rehearsal · resident growth pass",
         "chronicler/chronicler-growth-resident-inkblob-prompt.txt", "chronicler/chronicler-resident-inkblob-reply.json",
         "Write the post-episode resident chronicler JSON update for The Inkblob."),
        ("Axolotl — knowledge and growth", "Separate focused growth probe · not the full rehearsal",
         "growth-probe-prompt.txt", "growth-probe-reply.json",
         "Write the Axolotl growth update as JSON."),
    ]
    esc = html.escape
    sections = []
    for title, note, prompt_path, reply_path, user_message in cases:
        prompt = (episode_dir / prompt_path).read_text(encoding="utf-8")
        reply = (episode_dir / reply_path).read_text(encoding="utf-8")
        sections.append(f'''<section>
<h2>{esc(title)}</h2><p class="note">{esc(note)}</p>
<div class="columns"><div><h3>System prompt</h3><p class="source">{esc(prompt_path)}</p>
<pre>{esc(prompt)}</pre><h3>User message</h3><pre class="short">{esc(user_message)}</pre></div>
<div><h3>Model reply</h3><p class="source">{esc(reply_path)}</p><pre>{esc(reply)}</pre></div></div>
</section>''')
    held_path = "chronicler/chronicler-growth-resident-cat-held.json"
    held = json.loads((episode_dir / held_path).read_text(encoding="utf-8"))
    held_reply = json.dumps(held["reply"], ensure_ascii=False, indent=2)
    held_errors = json.dumps(held["errors"], ensure_ascii=False, indent=2)
    sections.append(f'''<section><h2>Cat — growth reply held during rehearsal</h2>
<p class="note">The last saved system prompt, parsed reply and validation errors; the exact retry exchange was not saved.</p>
<div class="columns"><div><h3>System prompt</h3><p class="source">{esc(held_path)} · prompt field</p>
<pre>{esc(held["prompt"])}</pre></div><div><h3>Parsed model reply</h3>
<p class="source">{esc(held_path)} · reply field, formatted as JSON</p><pre>{esc(held_reply)}</pre>
<h3>Validation errors</h3><pre class="short">{esc(held_errors)}</pre></div></div></section>''')
    return '''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Chroniclers — prompt and reply review</title><style>
:root{color-scheme:light; font-family:system-ui,sans-serif; color:#242334; background:#f5f3f8}
body{margin:0 auto; max-width:1800px; padding:1.5rem} h1{margin-bottom:.3rem} h2{margin-bottom:.2rem}
p{line-height:1.5} .intro{max-width:78rem} section{margin-top:2rem; border-top:1px solid #ccc5d5}
.note,.source{color:#625b70; font-size:.86rem} .source{overflow-wrap:anywhere}
.columns{display:grid; grid-template-columns:1fr 1fr; gap:1rem; align-items:start}
.columns>div{min-width:0} h3{margin-bottom:0} pre{white-space:pre-wrap; overflow-wrap:anywhere;
background:#fff; border:1px solid #d9d2e0; border-radius:.5rem; padding:1rem; margin-top:.5rem;
font: .86rem/1.55 ui-monospace,Consolas,monospace; max-height:75vh; overflow:auto}
pre.short{max-height:none} @media(max-width:800px){.columns{grid-template-columns:1fr} pre{max-height:55vh}}
</style></head><body><h1>Chroniclers: prompts and replies</h1>
<p class="intro">The saved system prompts and model replies are reproduced exactly as stored. The user message is shown separately. Each column scrolls independently. The full rehearsal stopped during the Cat's later growth pass; the Axolotl growth example is a separate focused probe. These are rehearsal materials, not applied story state. The model's JSON schema and any retry messages are not included in the saved prompt files and are not reconstructed here.</p>
''' + "\n".join(sections) + "\n</body></html>\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--episode-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    review = make_review(args.episode_dir)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(review, encoding="utf-8", newline="\n")
    print(f"Review written to {args.output}")


if __name__ == "__main__":
    main()
