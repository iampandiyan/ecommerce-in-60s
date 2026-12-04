# Deploy checklist: after every stage

## On my laptop
- [ ] Run the tests for what I changed
- [ ] Check that no secret or `.env` file is in the commit
- [ ] Commit and push (nothing deploys yet)

## On GitHub
- [ ] Actions -> Build & Deploy -> **Run workflow**
- [ ] Choose what to build, and whether to deploy
- [ ] Watch the run: tests, image build, push, deploy, rollout, smoke test

## On the server (only if this stage needs it)
- [ ] Create new secrets on the server, never in GitHub (do this before the run if the app needs them to start)
- [ ] Load the data
- [ ] Upload the photos (they are never stored in Git)

## On the live site
- [ ] Open it and try the new feature
- [ ] If the new version did not start, check that the old one is back, then read the run's log
