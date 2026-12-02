# Oklahoma Nuclear Accountability — Public beta launch kit

This is the small, publish-ready copy of the existing Automatic Updates Edition. The complete evidence archive stays in your previous ZIP. The launch interface adds a public-beta notice, correction instructions and a privacy explanation; all five reviewed data blocks remain byte-identical. The deployment publishes only `index.html`, `updates.json` and `social-preview.png`. The workflow creates a temporary staged copy with the actual Pages URL in Facebook/social metadata and a correction link only when repository Issues are enabled.

## Local preview (Windows)

Extract the ZIP. Install Python 3.10+ if needed. Double-click `START_OFFLINE_ATLAS.bat` for the existing website with the initial feed, or `START_LIVE_ATLAS.bat` to attempt periodic collection while the console is open. No live connections were tested in the build environment. No sample news is published.

## Publish once, update automatically

1. Install [Git for Windows](https://git-scm.com/download/win), [GitHub CLI](https://cli.github.com/) and [Python](https://www.python.org/downloads/). Create a GitHub account if needed. Review the whole website before publication. A public repository exposes its code, site content and committed update metadata; only publish material you intend to share.
2. From PowerShell in this extracted directory, run `powershell -NoProfile -File .\PREPARE_PUBLIC_REPOSITORY.ps1`. It runs tests, asks you to choose a NEW repository name and type `PUBLISH`, then uses GitHub's own login and creates the repository. It does not overwrite an existing repository, and it stops on errors. If Windows policy blocks scripts, use the manual alternative below rather than changing system-wide policy.
3. Open the repository's **Settings → Pages**. Under Source, select **GitHub Actions**. Ensure repository Actions and deployments are permitted. Enable Issues under Settings → General → Features if you want the public correction channel. Requests will be public; do not use Issues for confidential information. In Settings → Secrets and variables → Actions, optionally add `SEC_CONTACT` with a legitimate organization and contact email. Without it, three SEC checks are skipped, not fabricated.
4. Open **Actions → Refresh and publish public atlas → Run workflow**. Select `main`. The optional `force` input checks all targets rather than only those due. Wait for GitHub to report the actual Pages deployment URL; use that URL for Facebook. The scheduled workflow attempts runs twice an hour (17 and 47 minutes UTC); actual timing depends on GitHub and provider availability. Public-repository schedules may be disabled after prolonged inactivity. See Actions logs and the site's source-health panel.
5. Check the published site and `Latest developments`. The first run establishes an initial baseline. A successful deployment is not evidence that every source returned data. An unavailable feed must not be treated as no developments.

Manual alternative: create a new empty public repository, initialize and commit this package locally with Git, then push `main` to the remote supplied by GitHub. Include the hidden `.github/workflows/update.yml`. Do not upload your full research archive or secrets. Follow steps 3–5 above. Official instructions: https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site

## Validate

`py -3 deployment_check.py` validates the local public directory, the 17 configured monitor IDs, feed schema and byte hashes of the five reviewed data blocks. `py -3 deployment_check.py --url https://YOUR-ACTUAL-PAGES-ADDRESS/` checks the deployed site (replace the placeholder). It does not verify live source content. Workflow summaries report successful, failed, skipped and not-yet-checked sources.

Automatic leads are isolated from reviewed findings. The original atlas data blocks are intentionally locked by the hash manifest: if a future editorial update changes one of them, review the change and regenerate the baseline deliberately. Only `update_state.json` and `site/updates.json` are committed by automatic runs. Raw responses are archived locally during collection but are not automatically uploaded to a public repository or public Actions artifacts. Cloud raw snapshots are ephemeral in this configuration: download or arrange separate access-controlled evidence storage if permanent preservation is needed. Retained source hashes and Git history support follow-up, but are not a substitute for a raw evidence archive. Existing original research records remain in the previous complete ZIP.

No new APIs, current factual findings, public deployment or confirmed live connectivity are claimed. The cloud setup is prepared, not enabled. GitHub and source provider terms, rates and availability apply.

## Launch acceptance

Local validation: `py -3 -m unittest test_update_feed test_public_data test_deploy test_launch` and `py -3 deployment_check.py`. A DNS/network error prevented the initial state website request here; no live collector result is implied. Run the first workflow with force enabled and inspect source health. Confirm the deployed social-preview image and correction link, test the public URL on a phone and desktop, and review the full published claims. The correction process requires an owner to review submissions; no automatic editorial changes. The public issue channel can be disabled, in which case the site only offers a copyable draft. This is a beta release package, not a deployed service.

The publication scan found no matches for common credential prefixes, email-address patterns or local file paths in the HTML. That narrow scan is not a comprehensive privacy, legal or factual review. Preserve raw snapshots separately under appropriate access controls. The existing full research archive is retained separately.
