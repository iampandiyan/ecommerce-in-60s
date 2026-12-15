# Day 4: From my laptop to a live server

Video: [Day 4 on LinkedIn](https://lnkd.in/p/g_W4exhR)

How I deploy my demo online shop: I write and test code on my laptop, push it to a private GitHub repo, and click one button to put it on my own server. Pushing code never deploys anything.

This folder has what you need to build the same flow:

| File | What it is |
|---|---|
| [`SETUP.md`](SETUP.md) | One-time setup: a dedicated SSH key, GitHub secrets, image pull secret, app passwords. Each step has a **Check** line. |
| [`deploy.yml`](deploy.yml) | A starter GitHub Actions workflow for one service. Manual trigger, tests, build, push, deploy, roll back on failure, smoke test. |
| [`CHECKLIST.md`](CHECKLIST.md) | A tick list to follow after every stage of development |
| This README | The routine, a setup prompt and honest notes |

## What I do after each stage

1. **Test on my laptop.** Run the tests for what I changed.
2. **Commit and push.** Nothing deploys yet.
3. **Click Run workflow** on GitHub. Choose what to build, and whether to deploy.
4. **Watch the run.** It runs the tests again, builds the image, pushes it, deploys it, waits for the rollout, and rolls back by itself if the new version does not start. Then a smoke test calls the website.
5. **Do the manual server steps, if this stage needs them.** For my shop these were: create new secrets (always on the server, never in GitHub), load data, upload photos (they are never in Git), and check the result.
6. **Check the live site.** Open it and try the new feature.

## Use Claude Code to set it up

Paste this into Claude Code and fill the `<...>`.

```text
Create a GitHub Actions deploy for <my app> to my server. Rules:
- manual only (workflow_dispatch), nothing runs on push or pull request
- run the tests first and stop if they fail
- build the image and push it to ghcr.io tagged with the commit SHA
- deploy over SSH with kubectl, wait for the rollout, and roll back if it fails
- smoke test a URL at the end
- no secrets in the repo: keys and passwords come from GitHub Secrets or from the server
Then give me the one-time setup steps, with a check command after each step.
```

## Honest notes

- `deploy.yml` is a **simplified** version of the workflow I actually use. Mine builds nine services, renders Kubernetes manifests with Kustomize, and runs several smoke tests. This one deploys one service with `kubectl set image`. I checked the file's YAML syntax, but I have not run this exact simplified file on a server.
- It assumes a Linux server with **K3s** (or any Kubernetes with `kubectl`), and a Deployment for your app already created.
- It is a learning setup for one server. It has no staging environment, no approvals and no blue-green deploys.
