[English](README.md) | [日本語](README.ja.md)

# sensei-slides

**An agent skill that makes lecture and seminar slides people can actually follow: an AI-taught course built one session at a time, or a single talk from a paper or textbook.**

![From one request: the AI sets the storyline, then the slide order and links; where listeners would stop is filled; a check stops the build and has it fixed; slides and a read-aloud script are built; on the script page, opened live, you select text and write a comment, the AI finds it and answers on that same page (the list shows "New answers: 1"); and the next lecture follows (the course example, animated)](docs/flow-en.gif)

Version 0.13.0 (2026-12-16). **[Download the latest release](https://github.com/naito-kanato/sensei-slides/releases/latest/download/sensei-slides.zip)** (a ready-to-use work folder with the skill inside). Changes: [CHANGELOG.md](CHANGELOG.md) (in Japanese).

> **The instructions and check messages are in Japanese; the slides can be in another language.** Ask in English (or another language) and the slides, speaker notes, quiz and script page are made in the language of your request (you can also name a language), while the plans and the agents' instructions stay in Japanese. The checks count text by display width, so the same targets work for English. The samples on this page were made by asking in English ([examples/course_en](skills/sensei-slides/examples/course_en), [examples/zemi_en](skills/sensei-slides/examples/zemi_en)).

You ask an AI coding agent (Codex, Claude Code; Antigravity and GitHub Copilot can read it too), and it produces a **PowerPoint deck (.pptx), a read-aloud script, and an HTML page** that shows each slide next to its script, where you leave comments and answer quiz questions. The answers come back on the same page, in a sidebar next to each comment.

| Course | Talk |
|---|---|
| From a topic or a PDF, the AI plans an N-session course and builds one session at a time. It reads your quiz answers and comments, then adjusts the next session. | One deck from a paper, a textbook section, your own figures, or earlier slides: lab seminars, conference talks, or a "solo seminar" to understand a paper yourself. |
| ![Course example: script page](docs/en-course-notes.jpg) | ![Talk example: script page](docs/en-zemi-notes.jpg) |
| Sample: AI literacy course, lecture 1, "What Generative AI Actually Computes" (18 slides) | Sample: paper review, "Observation of Gravitational Waves from a Binary Black Hole Merger" (Abbott et al., PRL 2016, CC BY 3.0; 18 slides) |

The samples were not picked for quality: we chose a topic, asked once in English, and show what the current version made. We only changed where the scripts look for the skill and the paper pages and where they write the deck, so that they build inside this repository. The course samples (English and Japanese) were made with an earlier version: after later rule changes, we edited a few key points in their design memos, and one sentence of the Japanese script (how it points at the flow chart), by hand. Their slides were not rebuilt. The next version will replace them with samples made by the current version. The same topics made in Japanese are in [examples/course](skills/sensei-slides/examples/course) and [examples/zemi](skills/sensei-slides/examples/zemi).

The finished script pages (HTML) of the samples are in [samples/](samples). Download the repository (Code → Download ZIP, or clone) and open one in your browser to read it.

**Try a sample live** (from the top folder of the downloaded repository; needs only Python 3.10 or later):

```bash
python tools/try_sample.py --en   # copies the sample to a temporary folder and opens it live (your browser opens)
```

To stop, press Ctrl+C in that window.

**Course sample** (slides 1–4)

![Course sample, slides 1-4](docs/en-course-slides-1.jpg)

<details>
<summary><b>All remaining slides (5–18)</b></summary>

![Course sample, slides 5-18: body, summary, quiz and answers](docs/en-course-slides-2.jpg)
</details>

**Talk sample** (slides 1–4)

![Talk sample, slides 1-4](docs/en-zemi-slides-1.jpg)

<details>
<summary><b>All remaining slides (5–18)</b></summary>

![Talk sample, slides 5-18](docs/en-zemi-slides-2.jpg)
</details>

## Same request, without the skill

We gave the talk sample's request (same paper, same audience, 20 minutes) to an AI agent without the skill, once in English and once in Japanese. Only two lines changed: "use your own design" instead of the template, and "put a read-aloud script in the speaker notes", so that both decks come with a script. Each deck was then scored on a 100-point rubric for how easily the audience can follow: what they don't know yet, links between slides, how much is on each slide, figures and labels, and the conclusion. Two AI raters scored each deck without knowing how it was made, and the table shows their average. One run each, with no human raters; the rubric is close to the ideas behind this skill, so take the numbers as a rough guide.

| | Without the skill | sensei-slides |
|---|---|---|
| English talk | 76 | 91 |
| Japanese talk | 74.5 | 90 |

Without the skill the slides look richer. They lost most points for putting too much on each slide, using new terms without explaining them, and moving to the next slide without saying how it follows. Three matching slides from the English decks:

![Same request: three matching slides without the skill (left) and with sensei-slides (right)](docs/compare-en.jpg)

## Design principles

AI-made slides often look tidy but leave gaps that only the AI can fill. The skill is built on five principles, each checked before and after the deck is built.

1. **Inference distance: find where the listener gets stuck.** The plan is read as the listener (by a small separate agent that looks only at this; the writer also avoids the same gap types from the start), writing out every premise the listener would have to supply. Each one is then fixed inside the flow (an earlier mention, a one-line aside, a sentence in the script), at a level set by how much the listener already knows and by their field, role or purpose: an electrical engineer is satisfied at the equivalent circuit, a particle theorist asks for deeper principles, and a lay investor wants to know who earns what, and when (see [the landing point of an explanation](docs/landing-point.md)). To set it, the skill first asks in chat, in one message, what field the listener works in and in what situation and for what purpose they are learning (once per course; for each new talk), then asks how much they already know with buttons. If an answer leaves something unclear that would change the content (an unfamiliar word, an unclear goal), it asks once more in chat, up to three questions, before it starts.
2. **Beats: order by question and answer, not by the source.** Situation → complication → question → answer. You pick one of 13 story patterns, and the answer comes first (talks, pyramid style) or last (courses). Each slide states its conclusion, and the steps from slide to slide (and so / but / therefore) are checked.
3. **Catch the writer's blind spots with checks.** Two agents make the deck (design and build), a small separate agent audits only the inference distance in between (principle 1), and scripts check the spots writers miss every time: no question to hook the audience early, the same data on two slides, unchecked facts, too much text. Each agent gets rules only where it stumbles every time; the rest is left to the model.
4. **Look for numbers before choosing the storyline.** The design agent first looks for pairs of comparable numbers and clear surprising facts that break a common assumption; these become the "but" of the story. "Nothing found" is a valid result, so numbers are never forced. Each number carries its source, date, denominator, and one reading under which it would not be surprising.
5. **Do not strengthen qualifiers.** In a multi-step pipeline, a source's "is considered" can grow into "is required" by the time it reaches a slide. If a checked fact has a qualifier and the slide that uses it does not, the check flags it.

### Form and amount

- **How text is laid out.** You choose a body form for each slide (cause → effect, labels, cases, steps, a question and its result…). Each form has fixed slots, and the facts go into those slots. Figures are chosen by purpose first (compare, trend, breakdown, mechanism…), then by kind.
- **Amount and emphasis, checked on the rendered slides.** Overflow, overlaps, characters per slide and per line, and the gap between text and figures are measured on the rendered slides (the layout is computed from the .pptx the way PowerPoint lays it out; when PowerPoint is installed, the finished round is also rendered in PowerPoint to confirm). A deck is not called done until the final check passes.

## Quick start

1. Download the zip above and unzip it.
2. Open the folder in your agent (in Codex, mark it as trusted).
3. Ask, for example "Make slides from paper.pdf" or "Make a course on …". The deck is made in the language you ask in (「〇〇.pdf のスライドを作って」 gives a Japanese deck). Before it starts, the agent posts the settings and says which language it will use.

The agent first checks Python (3.10+), whether PowerPoint is installed (optional) and Japanese fonts. It asks before installing missing packages into a local `.venv`.
To add only the skill to a project you already have, run this in that folder (needs Node.js; it asks which agents to install for):

```bash
npx skills add naito-kanato/sensei-slides
```

It installs only the skill (`skills/sensei-slides/` in this repository), without the README images or the tests. Update it later with `npx skills update sensei-slides`.

Full instructions are in the Japanese README ([README.ja.md](README.ja.md)) and in `how_to_use.html` inside the zip (switch it to English with the button at the top right).

## License

[MIT](LICENSE). The talk example uses figures from Abbott et al., *Phys. Rev. Lett.* **116**, 061102 (2016), CC BY 3.0, with attribution (`skills/sensei-slides/examples/zemi/src/ATTRIBUTION.md`, `skills/sensei-slides/examples/zemi_en/paper_figs/ATTRIBUTION.md`).
