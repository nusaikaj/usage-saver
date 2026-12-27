<p align="center">
  <img src="images/banner.png" alt="usage-saver: study more before you hit your Claude limit" width="100%">
</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-13835A" alt="MIT license"></a>
  <img src="https://img.shields.io/badge/version-0.3.0-13251C" alt="Version 0.3.0">
  <img src="https://img.shields.io/badge/works_on-Free_plan-13835A" alt="Works on the Free plan">
</p>

A Claude skill for students. Give it a semester of lecture notes or a whole code project, and it searches first, so Claude reads **only the parts that answer your question**.

## Ask your notes

Put your PDFs and slides in a ZIP, attach it, and say `ask notes. How do I prevent overfitting?`

```text
notes.zip  →  search every page  →  best matching pages  →  answer with page numbers
```

This is what the search returns for the [12-page sample](examples/sample-notes.pdf) in this repo:

```text
=== sample-notes.pdf, page 5 ===
Overfitting and Underfitting
An overfitted model memorizes noise: training error is low and
validation error is high. Prevent it with more data, a simpler model,
regularization or early stopping. An underfitted model does badly
on both sets.

[Read 241 of 2,410 characters, 10% of these notes]
```

- Reads PDF, PPTX, DOCX, TXT and MD, alone or in a ZIP
- Ranks pages with BM25, a standard search method, in [one Python file](skills/usage-saver/scripts/notes.py)
- Searches Tamil and Sinhala script as well as English
- Tells you when pages are scans or pictures with no text to search

## Ask your project

Put your project in a ZIP, attach it, and say `ask project. Why does login fail after an hour?`

- Finds the matching functions, classes and routes, and answers with file and line numbers
- Returns only the lines to change, not the whole file again
- Skips `node_modules`, build output, lock files and `.env`, and hides values that look like keys
- Reads Jupyter notebooks without their outputs

As a check, I searched the source of the Python library [requests](https://github.com/psf/requests), about 217,000 characters, for "redirect strips authorization header". The search returned three pieces of `sessions.py`, 1.8% of the code.

Then say `project card` to get a one-page summary of your project. Paste it into each new chat instead of explaining everything again.

## Shorter answers with `save mode`

![The normal answer has eight parts, including a table, seven methods and code. The save mode answer has a short definition, three methods and one caveat.](images/compare.png)

<sub>From a real test in two new chats, translated from Tamil. Originals: <a href="images/normal.png">normal</a>, <a href="images/save-mode.png">save mode</a>. Need the rest? Say <code>more</code>.</sub>

## Commands

| Say this | What you get |
|---|---|
| `ask notes` | An answer from your own notes, with file and page numbers. |
| `ask project` | An answer or fix from your own code, with file and line numbers. |
| `project card` | A one-page project summary to start each new chat with. |
| `exam prep` | Five questions per topic from your notes, then marking and a list of weak spots. |
| `save mode` | Short, direct answers for the rest of the chat. Say `normal mode` to turn it off. |
| `handoff` | A summary of a long chat to paste into a new one, so you can carry on there. |
| `plan my prompt` | One complete prompt made from a rough idea and several questions. |

Ask in any language you like. Only the command words are in English.

## Install

**Claude app**

1. Download [usage-saver.zip](dist/usage-saver.zip).
2. In Claude's settings, turn on **Code execution and file creation**.
3. Go to **Customize > Skills**, click **+**, then **Create skill > Upload a skill**, and choose the ZIP. If you see **Plugins** in the sidebar instead, use **Add > Upload plugin**.
4. Start a new chat and say `ask notes`, `ask project` or `save mode`.

**Claude Code**

```bash
git clone https://github.com/nusaikaj/usage-saver.git
mkdir -p ~/.claude/skills
cp -r usage-saver/skills/usage-saver ~/.claude/skills/
pip install pypdf   # needed for PDF notes
```

## FAQ

**Does it raise or bypass my limit?**
No. It helps you use less of the limit you have.

**Why a ZIP?**
A PDF attached directly can be loaded into the chat in full. Inside a ZIP, the skill can open just the pages it needs.

**How much does it save?**
Real usage hasn't been measured yet, so this page gives no percentage for your limit. The figure in the example is the share of the notes' text that was read. Loading the skill also uses a little of your limit, so one quick question may not save anything.

**I use Claude Code. Do I need this?**
Less so. Claude Code already searches your files. `ask project` is mainly for the Claude chat app.

**Is my project safe to upload?**
The search tool skips common secret files and hides likely keys, but it can't catch every one. Remove real passwords and keys before you make the ZIP.

**Can it read scanned notes or diagrams?**
Not by search. It tells you when pages have no text, so you can attach those as images.

**Is it finished?**
It's an early version. The search tools have automated tests. `ask notes`, `ask project`, `save mode` and `handoff` have each had a first try in the Claude app. `project card`, `exam prep` and `plan my prompt` still need one.

## Contributing

Tried it? [Share your result](../../issues/new/choose). Tests in other languages are especially useful. The instructions are in [SKILL.md](skills/usage-saver/SKILL.md) and the search tools are [notes.py](skills/usage-saver/scripts/notes.py) and [project.py](skills/usage-saver/scripts/project.py). Run the tests with `python -m unittest discover tests`.

## License

[MIT](LICENSE) © Nusaik Ahamath. An independent project, not made or endorsed by Anthropic.

Built with help from Claude.
