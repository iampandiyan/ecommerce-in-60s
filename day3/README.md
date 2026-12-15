# Day 3: Eight prompting strategies

Video: [Day 3 on LinkedIn](https://lnkd.in/p/gdQsp_rs)

Claude Code wrote the code for my demo online shop. These are the eight strategies I used to guide it.

| # | Strategy | In one line |
|---|---|---|
| 1 | [Rules first](prompts.md#1-rules-first) | Keep your rules in a file Claude reads in every session |
| 2 | [Roles](prompts.md#2-roles) | Review from different roles, and ask what you need to do yourself |
| 3 | [Talk before code](prompts.md#3-talk-before-code) | Discuss options and cost before any plan or code |
| 4 | [Small steps](prompts.md#4-small-steps) | Work from a plan in phases, one step at a time |
| 5 | [Verify](prompts.md#5-verify) | Run tests after every major change, and learn from failures |
| 6 | [Resume](prompts.md#6-resume) | Save the important points, then start a clean session |
| 7 | [Learn](prompts.md#7-learn) | Record what was built and why, with an interview question |
| 8 | [Markdown files](prompts.md#8-markdown-files) | One file per topic, so you can review it later |

## Files

| File | What it is |
|---|---|
| [prompts.md](prompts.md) | For each strategy: my prompts and a template you can copy |
| [CLAUDE.template.md](CLAUDE.template.md) | A starter rules file for your own project |
| [STUDY_GUIDE.template.md](STUDY_GUIDE.template.md) | The learning notes format, with three entries from my project |
| [memory-handoff.template.md](memory-handoff.template.md) | A handoff note for moving to a new session |

## How to try it

1. Copy `CLAUDE.template.md` into your project as `CLAUDE.md` and fill in the `<...>` parts.
2. Copy `STUDY_GUIDE.template.md` as `docs/STUDY_GUIDE.md`.
3. Pick one template from `prompts.md` and use it on your next task.

## Links

- Live site: https://ecommerce.humanvoice.in
- Architecture: https://humanvoice.in/architecture
- Design review before any code: [Day 2](../day2/)
