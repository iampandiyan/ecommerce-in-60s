# My prompts, with templates

**My prompts** are what I typed while building the project, with spelling and grammar fixed, some shortened, and private details removed.
**Templates** are rewritten for you to copy. Replace the `<...>` parts. Some templates ask for more than my original words did.

## 1. Rules first

I keep my project rules in a file named `CLAUDE.md`. Claude Code reads it at the start of every session.

**Some of my rules:**

- Tests for every flow, including failure paths.
- No secrets in the repository.
- Deploys are manual.
- Model names, embedding dimensions and URLs are config-driven, not hard-coded.

**My prompt, added later after a deploy problem:**

> Going forward, please don't assume anything and add it in the code. It causes the issue.

**Template:**

```text
Create a short CLAUDE.md for this project with these rules:
- <how you test>
- <what must never be in the repository>
- <when you may commit or deploy>
- Do not assume names, settings or library behaviour. Look them up or run it.
  If you cannot verify something, say so.
```

A fuller starter file: [CLAUDE.template.md](CLAUDE.template.md)

## 2. Roles

**My prompts:**

> Decide the different roles needed for this development, get a review from all of them, and give me the complete plan.

> Are we still planning to have an individual image for each product? Will it increase the space and create an issue on the server? Decide different roles to review this point and give me your suggestion. How can we achieve this with the cheapest option in terms of cost and resource usage?

**Roles between me and Claude:**

> Every time you complete the steps, you need to guide me on what I need to do next.

> You build end to end for the plan we already discussed. And tell me what I need to do to deploy it on the server.

**Templates:**

```text
I want to <feature or decision>. My limits are <cost / time / server size>.
Decide the different roles needed, review it from each role's point of view,
and give me your suggestion.
```

```text
For <task>, tell me what you can do and what I need to do.
Give me my steps one by one, with the exact commands and what I should send back to you.
```

## 3. Talk before code

**My prompts:**

> First tell me what AI use cases are planned so far. Don't create any plan. Let's have an in-depth conversation and brainstorm before we move further.

> This time, tell me what is the default that the job requirements need, and what is optional. What is the cost involved in each?

> Search the internet and give me the cheapest options.

> Before we guess, search the internet and identify which embedding model is suitable for our use case.

**Template:**

```text
I want to <goal>. Do not write code and do not make a plan yet.
Is there a better, more efficient or cheaper way to do this?
Search the internet for current technologies and frameworks, and give me the sources.
List the options, mark each as DEFAULT or OPTIONAL, and give the cost of each.
```

## 4. Small steps

**My prompts, after I approved a plan:**

> Approved defaults, start with D1.

> Go ahead with step 2, the ledger.

> Go ahead with step 3, the gateway.

> Commit and push, and then start the next step.

**Template:**

```text
Give me an implementation plan broken into phases. Wait for my approval.
Then do only phase 1: implement it, test it, and tell me what changed.
Start the next phase only when I say "go ahead".
Commit only when I ask.
```

## 5. Verify

**My prompts:**

> We need to test with JUnit test cases before we commit the code.

> We need to run the test cases after every major change.

> Do we have new test cases written for the code changes done in this session?

> Why was it not detected locally before we committed? How can we avoid such an issue going forward?

When the full test run was slow, I changed the rule: run only the new tests after each step, and the full tests at the end.

**Templates:**

```text
After every major change, run the tests for the code you changed.
Tell me what passed, what failed and what you did not run.
```

```text
This failed. Here is the full log: <paste the log, with secrets removed>
Why was it not caught during development? How do we prevent it, and what does that cost?
Write the lesson down so that you follow it in later sessions.
```

## 6. Resume

**My prompts, when a session became too long:**

> I am going to start a new session. Save anything you want to save.

> Save everything you want to add. I am going to start a new session and develop the next milestone.

**Templates:**

```text
I am going to clear this chat. Save to memory what a new session needs:
what is done, what is pending, decisions and why, what is not verified,
and any tool problems we hit. Do not save secrets.
```

```text
Read your memory and the handoff note. Tell me where we stopped and what is next.
Check the repository before you rely on the note. Do not change anything yet.
```

An example note: [memory-handoff.template.md](memory-handoff.template.md)

## 7. Learn

**My prompts:**

> Whenever we write code, we need to add a high-level small note in a Study Guide about what concept we implemented and why. I will use this document for my interview preparation.

> Explain in detail. What is it? What is the purpose? How does it work? What is the cost to run it frequently?

**Template:**

```text
For every new concept or design decision, add a short entry to docs/STUDY_GUIDE.md
in the same change: What, Why, Where in the code, which Test proves it,
and one likely Interview Question with a one-line answer.
```

The format with real entries: [STUDY_GUIDE.template.md](STUDY_GUIDE.template.md)

## 8. Markdown files

**My prompts:**

> Could you please update LOCAL_SETUP.md? I will follow it from there.

> I want to run every command on the server. So update the server setup file.

> Make sure that you record all the measurements in the docs folder in a new .md file.

**Template:**

```text
Keep a separate .md file for each topic in docs/:
LOCAL_SETUP.md (run on my laptop), SERVER_SETUP.md (deploy), STUDY_GUIDE.md (learning notes).
Update the matching file in the same change as the code. I will follow the steps from the file,
so write exact commands and say which ones you have not verified.
```

## Before you share your own prompts

Remove server addresses, user names, API keys, private paths and pasted server output.
