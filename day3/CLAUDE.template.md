# Project: <name> (copy this file into your project as CLAUDE.md)

<One or two lines: what you are building and why.>
Plan: `docs/PLAN.md` (follow its milestones and decisions).

## Stack
<languages, frameworks, database, where it runs>

## Rules
1. **Study Guide:** when code introduces a concept or design decision, add a short entry to `docs/STUDY_GUIDE.md` in the same change.
2. **Tests for every flow:** no feature without tests. Cover failure paths, not only the happy path.
3. **No secrets in the repository.** Use environment variables locally and a secret store on the server.
4. **Config-driven:** model names, embedding dimensions and URLs are not hard-coded.
5. **Do not assume.** Look up names, settings and library behaviour in the repository or run the real thing. If you cannot verify something, say so.
6. **Verify:** run the affected tests after every major change and report what passed, failed or was not run.
7. **Deploys are manual.** Do not add automatic deploy triggers.
8. **Commit only when I ask.**
9. <your own rule, for example how to store money: whole numbers in the smallest unit, never floating point>

## Docs
One file per topic in `docs/`: `LOCAL_SETUP.md`, `SERVER_SETUP.md`, `STUDY_GUIDE.md`.

## Working together
Before a big feature, discuss options and cost first. Give a plan in phases and wait for my approval.
Tell me which steps you will do and which steps I need to do.
