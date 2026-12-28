[English](README.md) | [日本語](README.ja.md)

# sensei-slides

**Ask in one line and get slides that leave you able to explain the topic in your own words. While you read, you can ask the AI right on the page.**

This is a skill for AI coding agents such as Codex and Claude Code. Give it a paper or textbook PDF, or just a topic, and say "make slides from this with sensei-slides". You get three things:

- A PowerPoint deck (.pptx) you can edit
- A read-aloud script in the speaker notes, with sources
- A page (HTML) that shows each slide next to its script. Comment on a sentence or a figure, and the answer appears on the same page

Version 1.0.0 (2026-12-28). **[Download the latest release](https://github.com/naito-kanato/sensei-slides/releases/latest/download/sensei-slides.zip)** (a ready-to-use work folder with the skill inside). Changes: [CHANGELOG.md](CHANGELOG.md) (in Japanese).

> The instructions inside the skill and the check messages are in Japanese. The slides, script and page are made in the language you ask in.

## What happens when you ask

1. **The AI asks two things.** What does the viewer already know? What do they want to be able to explain afterwards?
2. **It decides how many lectures to split the topic into and asks you to confirm.** After that, you just wait
3. **The first AI makes the deck**, looking at every rendered slide and fixing it
4. **A second AI reads it as the viewer.** It writes down where they would get stuck, where the slides only assert something, and which slides do not lead to the answer. Then it fixes them
5. **A third AI checks only whether it is correct**: numbers, directions, reasoning and overstatement, against the sources
6. **You get the address of the page.** Write comments, say "answer my comments", and the answers appear there. Whatever you stumbled on feeds into the next lecture

An AI is bad at seeing the gaps in its own explanation, so the reviewing and the checking go to AIs that did not make the deck.

## Sample

One lecture (23 slides), made from a one-line request and one reply to the two questions. It is the first result, not picked from several. The learner's reply and the two comments were written for this sample. Edits by hand: one source line on a slide, the source labels in the answers, and where one comment is attached.

> Make me a lecture on how GPS knows where I am, and why it has to care about relativity.
>
> (Reply to the two questions) I use maps on my phone every day but never studied physics past high school. … Afterwards I'd like to explain to a friend how the phone works out where I am, why it needs that many satellites, and why GPS would go wrong if nobody corrected for relativity.

![The page: slides next to the script, with comments and answers in the list on the right](docs/sample-notes.jpg)

![Sample slides 1-4](docs/sample-slides-1.jpg)

<details>
<summary><b>All remaining slides (5-23)</b></summary>

![Sample slides 5-23](docs/sample-slides-2.jpg)
</details>

The page itself is in [samples/](samples/How%20GPS%20knows%20where%20you%20are_script.html). Download it and open it in your browser. A second sample, a seminar talk made from the AlphaFold paper, is in the [Japanese README](README.ja.md).

## Quick start

1. [Download the zip](https://github.com/naito-kanato/sensei-slides/releases/latest/download/sensei-slides.zip) and unzip it
2. Open the folder in Codex, Claude Code, Antigravity or Copilot in VS Code
3. Ask: "Make slides from this PDF with sensei-slides" or "Make me a course on … with sensei-slides"

You also need Python 3.10 or later. The AI asks before installing missing packages. PowerPoint is optional.
To add only the skill to a project you already have (needs Node.js):

```bash
npx skills add naito-kanato/sensei-slides
```

## What it is and is not for

| Good for | Not for |
|---|---|
| Understanding a paper or textbook on your own | One quick slide |
| Preparing a seminar talk, self-study courses | Slides meant to impress |

- One lecture takes tens of minutes and uses a lot of tokens
- An AI makes it, so mistakes can remain. It tells you what it could not confirm

## More

[Usage, folders and tests](docs/usage.ja.md) and [frames and templates](docs/templates.ja.md) are in Japanese. [The landing point of an explanation](docs/landing-point.md) (how far to explain for a given listener) is in English.

**Slides that contain figures from papers or textbooks** are for a class seminar or your own study. The skill credits each figure it cuts out. Before you post, distribute or present them elsewhere, check the licence of the paper (such as CC BY) or ask the publisher. The script page contains the slide images too.

## License

[MIT](LICENSE). Figures from the paper in the Japanese sample: [CC BY 4.0](samples/ATTRIBUTION.md)
