# Publishing to GitHub: instructions for the user

**Manual guide; not executed by task 09.5.** Publishing requires a separate explicit
request. It does not install the GitHub CLI, configure credentials, change remotes,
create repositories, push, create tags/releases or deploy automatically.

## Situation of this delivery

The checkout is already a Git repository, branch `master`, with origin
`https://github.com/paablobs/docvernia.git`. The publication of `207ee3e` was requested
by the user and verified before starting 09.5. This closure's commit is
**local**; see `git log -1` for its hash. Do not assume it reached the remote
because it is documented here, nor that the Actions workflow has already passed.

**For this checkout use route A.** Do not create another repository, do not run
`git init`, do not rename the branch and do not replace origin. Route B is only for
a Git copy that truly has no origin and for a new empty repository.

All blocks are for Bash on Ubuntu WSL, from the checkout root. Read
the conditions before running; do not paste all the blocks from both routes.

## Pre-review, before any remote operation

```bash
git status --short --branch
git diff --stat
git diff --cached --stat
git log -5 --oneline
git remote -v
git ls-files
```

Review locally the files and commits you intend to publish, not just the ignored
files. `.gitignore` **does not remove a secret that is already versioned**, and a push
publishes the reachable commits, including their history. Do not include `.env`, API
keys, passwords, tokens, private corpora, indexes, weights, environments, logs or
private reports. The chosen demo reports contain public fictitious data; they are not
permission to publish future reports.

If you find sensitive information: **stop**, do not push and do not delete/rewrite
history automatically. Revoking/rotating a credential and cleaning its history
requires a deliberate procedure; deleting the file in the latest commit does not
remove earlier versions. This delivery's review is not an exhaustive audit of
secrets in the history. Do not share output containing credentials in URLs.

Check [MIT and attributions](../THIRD_PARTY_NOTICES.md), rights over all
files and the desired visibility. Keeping it private is not a substitute for removing
secrets. Authenticate with your existing GitHub mechanism (HTTPS through a credential
manager or SSH configured by you). Do not put tokens in URLs/commands,
repo files or screenshots; no API keys need to be created to run Docvernia.

The closure already contains its local commit. If there are additional uncommitted
changes, do not include them blindly: review their purpose and authorship, add **explicit
paths** and make a deliberate commit with an existing identity. Do not use `git add .`,
invent an identity, modify global configuration or discard other people's changes. To
check the software without GPU/Ollama, see [the closure checks](v1-status.md).

## Route A: origin already exists (current case)

1. Check that `git remote get-url --all origin` and
   `git remote get-url --all --push origin` point only to the same expected
   destination **without embedded credentials**. If they do not match
   your intent, stop; do not change the URL or delete origin reflexively.
2. Only after approving publication, update remote references and review
   divergence. `fetch` uses network/authentication and updates local references,
   but does not merge or push:

```bash
branch=$(git symbolic-ref --quiet --short HEAD) || exit 1
test -n "$branch" || exit 1
git fetch origin || exit 1
git log --oneline "origin/$branch..HEAD" || exit 1
git log --oneline "HEAD..origin/$branch" || exit 1
```

For the current delivery `branch` must be `master`. If an error appears for a
nonexistent remote branch, stop and review; do not automatically turn this case into
repo creation. The first log shows local commits to send, the second
remote commits not yet incorporated. If the second is not empty, or there is divergence,
review with the user; do not pull/rebase/merge/reset or force-push automatically.

3. Confirm a clean tree, the reviewed commits/destination and consent to
   send. Then, and only then, the user can run:

```bash
test -z "$(git status --porcelain)" || exit 1
branch=$(git symbolic-ref --quiet --short HEAD) || exit 1
git push origin "$branch"
```

If there are no new commits, Git may say it is already up to date. If it fails due to
permissions, branch protection or non-fast-forward, keep the error and review the
cause: do not use `--force`, change visibility or skip policies.

## Route B: no origin exists and the user wants a new repository

**It does not apply to this delivery's checkout.** If origin exists, go back to A.

1. With your GitHub session and appropriate permissions, create a repository in the
   chosen account or organization. Decide visibility explicitly; private is a
   prudent option, not a guarantee of confidentiality.
2. Create it **empty**, without initializing a README, license or `.gitignore`: those
   files and their history are already in the local repository. Do not use importers
   that receive private documents or create a second history by accident.
3. Copy its HTTPS URL without credentials. In a Git copy without origin, this block
   asks for that URL and only adds origin if it matches GitHub and contains no
   authentication data or shell characters. Confirm the destination first:

```bash
if git remote get-url origin >/dev/null 2>&1; then
  printf '%s\n' 'STOP: origin already exists; use route A.'
else
  read -r -p 'HTTPS URL of the empty GitHub repo, no credentials: ' remote_url
  if [[ "$remote_url" =~ ^https://github\.com/[A-Za-z0-9-]+/[A-Za-z0-9_.-]+\.git$ ]]; then
    git remote add origin "$remote_url"
  else
    printf '%s\n' 'URL not accepted; review without changing remotes.'
  fi
fi
```

4. Review `git remote -v` and the earlier checks. If the repository is truly empty
   and you approved sending all reachable commits, publish the current branch,
   without renaming it or overwriting remote history:

```bash
test -z "$(git status --porcelain)" || exit 1
branch=$(git symbolic-ref --quiet --short HEAD) || exit 1
git push -u origin "$branch"
```

If Git rejects the push because the remote already has history, stop. Do not delete
the repository, force the push or resolve someone else's history automatically.

## Verification after the manual push

With the same approved remote/branch and after the push finishes successfully:

```bash
branch=$(git symbolic-ref --quiet --short HEAD) || exit 1
local_sha=$(git rev-parse HEAD) || exit 1
remote_sha=$(git ls-remote --exit-code origin "refs/heads/$branch" | cut -f1)
test -n "$remote_sha" && test "$local_sha" = "$remote_sha" || exit 1
git status --short --branch
printf 'Local/remote HEAD verified: %s\n' "$local_sha"
```

Also inspect the branch/commit on GitHub and that there are no sensitive files.
A matching SHA confirms publication of that branch, **not** remote tests nor
that all branches/tags of the repository are the same. Review Actions separately
if you decide to verify CI: record the URL/commit/result actually observed, never
invent a PASS badge. No tag/release is published and visibility is not changed to
public as part of these commands.

## Official sources

Consulted on 2026-11-15; they are reference, not authorization to run their complete
recipes or their automatic `git add .`/creation/push examples:

- [Adding locally hosted code to GitHub](https://docs.github.com/en/migrations/importing-source-code/using-the-command-line-to-import-source-code/adding-locally-hosted-code-to-github).
- [Managing remote repositories](https://docs.github.com/en/get-started/git-basics/managing-remote-repositories).
- [Secret scanning and its limits](https://docs.github.com/en/code-security/secret-scanning/introduction/about-secret-scanning).

[Back to the v1 summary](v1-status.md). There is no automatic next task.
