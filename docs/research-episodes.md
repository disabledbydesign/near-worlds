# Research: making episodes

A first pass on 2026-11-29, not a literature review. **Read** means the page was fetched and summarized by a helper agent; **snippet** means only search results were seen. Check a source before leaning on it.

## Animation practice

- (Snippet) Usual order: script or synopsis, storyboard, animatic (timed rough cut), key poses, in-betweens, clean-up. A model sheet fixes character proportions. The animatic is for checking pacing and clarity before the expensive work.
- (Read) [Pixelblog 8](https://slynyrd.com/blog/2018/8/19/pixelblog-8-intro-to-animation): key poses first, add in-betweens only where needed; too many can make motion sluggish. Fewer frames held longer can keep the same loop time (8 at 80 ms, 4 at 160 ms). Check each frame for stray pixels. Judge energy, not smoothness.
- (Snippet) Pixel idles often need only 2 to 4 frames at 300 to 500 ms; every frame should read as a still ([guide](https://www.sprite-ai.art/guides/animation-principles)).
- Not found: a good source on premise or beat sheets for very short pieces. Toon Boom's pre-production page refused the request.

## Models that draw

- (Read, partly summarized) [PixelBench, arXiv 2611.20628](https://arxiv.org/html/2611.20628): agents write drawing programs, run them, look and revise. That loop beat one-shot answers by a wide margin; seeing the image mattered most for edits. Characters and creatures scored among the lowest. Animation tasks were tiny (2 to 3 frames). The models we have installed were not what it measured, as far as the summary shows.
- Inference: reuse a hand-made pet, give the artist model a look-and-revise loop, keep its job small.

## Multi-agent pipelines

- (Snippet) [Code2Video](https://arxiv.org/pdf/2510.01174): planner, coder, critic. [DATAREEL](https://arxiv.org/pdf/2604.25220): director, plan critic, coder, video critic. Both render from code and review the result.
- (Snippet) [AniME](https://dl.acm.org/doi/10.1145/3757374.3771455) and [AniMaker](https://arxiv.org/pdf/2506.10540): a director agent with specialists; aimed at generated video, which is further from our needs.
- (Read, mostly summarized) [AnimAgents](https://arxiv.org/html/2511.17906): stages for planning, ideation, scripting, design, storyboard. In a study of 16 professionals it beat a single agent on coordination and consistency; people valued being asked before major actions; some found the stages rigid.

## Story mechanics

- (Read) [Emily Short, "Storylets: You Want Them"](https://emshort.blog/2019/11/29/storylets-you-want-them/): a storylet is content, prerequisites, and effects on world state. It mentions a loop that repeats with growth over time. It gives no selection or cooldown rules; the rest period for the moth is our own idea.
- (Snippet) For model game masters, projects and a thesis keep dice and state changes in code and let the model narrate ([thesis](https://thesis.dial.uclouvain.be/server/api/core/bitstreams/9230d30f-73ba-4144-9050-6af6a2568f4d/content), [open-game-master](https://github.com/Lebbitheplow/open-game-master)).
- (Snippet) Long-running consistency is a known weak point ([benchmark](https://arxiv.org/pdf/2608.08160)).

## Still to look at

- Kreminski's survey of storylet designs.
- Whether the installed models can take images as input.
- How well each installed model writes, and draws through code, on our own small tasks.
