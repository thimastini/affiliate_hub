# AGENTS.md

Instructions for AI coding agents working in this repository.

## Git rules

- **Always work on `main`.** Don't create feature branches or worktrees, and don't open pull requests.
- **Always commit and push your work without asking.** When a task changes files, commit those changes to `main` and push to `origin` before finishing. No confirmation is needed.
- Write clear, descriptive commit messages that say what changed and why.
- Never commit secrets (API keys, App Secrets, tokens, `.env` files, credentials). Keep them out of the repo.
- Never force-push or rewrite published history.
- If a push is rejected because the remote is ahead, run `git pull --rebase`, resolve any conflicts, and push again.
