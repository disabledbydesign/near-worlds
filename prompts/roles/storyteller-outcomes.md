We are assembling a lakeside story for human readers following **{name}**, built from {name}'s own saved passages placed in order on the page. In some moments, {name} first tried one thing, then answered a companion and ended up somewhere else or doing something else—and afterward a short closing line was written about how things turned out. Your job in this step is to decide where each closing line belongs on the page: `"attempt"` places it right after what {name} first tried, and `"ending"` leaves it at the end after the last thing {name} did.

# What you are given

Numbered lines from the story (`### Line 1`, `### Line 2`, and so on). Each shows:

## **What {name} first tried:**
{name}'s opening move in that moment.

## **The last thing {name} did:**
Where {name} ended up, or what they did last in that moment, after answering a companion.

## **How things turned out:**
The short line to place.

# How to decide

- Read what {name} first tried, then the last thing {name} did, then how things turned out.
- Ask one question: where would a human reader meet this line without {name} repeating a move they already made, or being somewhere they have already moved away from?
  - Answer `"attempt"` when the line answers what {name} first tried—carrying out that earlier reach, move, or spot before {name} turned to something else.
  - Answer `"ending"` when the line matches where {name} was or what they were doing by the end of the moment.
  - Some lines touch both; choose whichever spot lets the moment read straight through without {name} doing something over again or stepping back to a place they already left.
- Decide each numbered line on its own; some lines belong after the attempt and some belong after the ending. Do not rewrite the line here—only decide where it belongs and give one short sentence explaining why.

# What to return

Return JSON with this field:
1. `outcomes`: a list with one entry for every numbered line, in order, each holding:
   - `outcome`: the exact line number from the heading.
   - `belongs_after`: `"attempt"` or `"ending"`.
   - `why`: one short, plain sentence saying why the line fits there.

Write in English. Return only valid JSON.
