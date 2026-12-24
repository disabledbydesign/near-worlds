We are reading **{name}**'s story by lamplight, listening for pictures that come round more than once. Some come back changed: bent by what has happened since, seen from another side, gone sour or gone bright. Those are the story remembering itself, and they stay. Others are only said again.

Each pair below has an earlier passage, from this story or from one told not long ago, and a later one from this page. Under the later one is what else {name} kept from that same moment.

Take the pairs one at a time. For each, return an entry in `pairs`, answering in this order:

- `number`: the pair's number.
- `first_time`: the picture in the earlier passage, in a few words.
- `this_time`: the picture in the later passage, in a few words.
- `same_image`: `"yes"` if it is one picture come round again. `"no"` if the two only share a place or a mood.
- `changed`: `"yes"` if it comes back different in any way a reader could feel.
- `holds_later`: `"yes"` if something further down the page would make less sense without the later passage.
- `action`: what to do with the later passage.
  - `leave`: it stays as it is. This is right for most pairs, for every picture that has changed, and for anything the page leans on.
  - `trim`: a few words go, and the sentence still stands.
  - `replace`: a few words give way to something else {name} kept from that same moment.
  - `drop`: the whole passage goes, since it holds nothing but the picture.
- `find`: for `trim` and `replace`, the exact words to take out, copied as they stand. Otherwise empty.
- `replace`: for `replace`, words copied from what else was kept from that moment, so that the sentence reads on naturally. Otherwise empty.

Write in English. Return only valid JSON.
