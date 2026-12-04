# One-time setup: laptop, GitHub, server

Do this once. After it, every deploy is one click.

**You need:** a Linux server (I used Ubuntu 24.04) with K3s installed, a Kubernetes Deployment for your app already created in a namespace, a GitHub repo, and a Dockerfile in the repo root.

```text
laptop  --git push-->  GitHub  --click "Run workflow"-->  GitHub Actions
                                                              |  1. run tests
                                                              |  2. build image, push to ghcr.io
                                                              |  3. SSH to your server (dedicated key)
                                                              v
                                                         server: kubectl set image ... -> wait -> roll back if it fails
```

Replace the `<...>` parts. Run one command at a time and use the **Check** line after each step.

## 1. Make a key only for GitHub (on your laptop)

```powershell
ssh-keygen -t ed25519 -C "github-actions" -f $HOME\.ssh\ci_deploy
```

Press Enter twice (no passphrase). `ed25519` makes a short, modern key. This key is only for deploys, so you can delete it if it leaks and nothing else is affected.

**Check:** two files exist: `ci_deploy` (private) and `ci_deploy.pub` (public).

## 2. Allow that key on the server

Show the public key on your laptop and copy the whole line:

```powershell
type $HOME\.ssh\ci_deploy.pub
```

On the server, as the user that will deploy:

```bash
echo "PASTE_THE_PUBLIC_KEY_LINE_HERE" >> ~/.ssh/authorized_keys
```

**Check** (laptop): `ssh -i $HOME\.ssh\ci_deploy <user>@<server-ip> "echo ok"` prints `ok`.

## 3. Let that user run kubectl

K3s keeps its config in a root-only file by default. I set K3s to write it readable by my deploy user's group. In `/etc/rancher/k3s/config.yaml`:

```yaml
write-kubeconfig-mode: "0640"
write-kubeconfig-group: <deploy user's group>
```

Restart K3s after changing it (`sudo systemctl restart k3s`).

**Check** (server, as the deploy user): `kubectl get nodes` lists your node.

## 4. Let the cluster pull your private image

Create a GitHub token: GitHub -> Settings -> Developer settings -> Personal access tokens -> Tokens (classic) -> scope **read:packages** only. Then on the server:

```bash
kubectl create namespace <namespace>
kubectl -n <namespace> create secret docker-registry ghcr-pull --docker-server=ghcr.io --docker-username=<github-username> --docker-password=<the-token>
```

Your Deployment must use it: `imagePullSecrets: [{name: ghcr-pull}]`.

**Check:** `kubectl -n <namespace> get secret ghcr-pull` lists it.

## 5. Give GitHub the three secrets

Repo -> Settings -> Secrets and variables -> Actions -> New repository secret:

| Secret | Value |
|---|---|
| `VPS_HOST` | your server IP or host name |
| `VPS_USER` | the deploy user |
| `VPS_SSH_KEY` | the full content of the private file `ci_deploy`, with the BEGIN and END lines |

Also set Settings -> Billing -> Actions spending limit to **$0**, so a mistake can never cost money.

**Check:** the three names show in the secrets list. Never commit these values.

## 6. Create the app's passwords on the server (not in GitHub)

```bash
kubectl -n <namespace> create secret generic app-db --from-literal=DB_PASSWORD="$(openssl rand -base64 24 | tr -d '/+=')"
```

The password is made on the server and never printed or stored in Git. Your Deployment reads it as an environment variable.

**Check:** `kubectl -n <namespace> get secret app-db` lists it.

## 7. Add the workflow and run it

Copy `deploy.yml` from this folder to `.github/workflows/deploy.yml` in your repo, change the four values in `env:`, commit and push. Pushing does not deploy.

Then: GitHub -> Actions -> **Build & Deploy** -> **Run workflow**.

**Check:** the run is green and the smoke-test URL answers 200. To test the rollback, run it once with an image that cannot start, and watch the previous version come back.

## When something fails

| Symptom | Likely cause |
|---|---|
| `Permission denied (publickey)` | the public key is not in `authorized_keys`, or the private key was pasted without the BEGIN/END lines |
| `kubectl: command not found` or `connection refused` | step 3: the deploy user cannot read the K3s config |
| `ImagePullBackOff` | step 4: missing `ghcr-pull`, or the token lacks `read:packages` |
| `denied` when pushing the image | the repo's workflow permissions need `packages: write` (it is in the file) |
