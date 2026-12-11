# AGENTS.md

- Repo: tasirin-weather-ai — local specialized weather AI (general, not one village).
- Language: English (repo/UI), comments may be Indonesian.
- Audit = read-only + findings file:line + severity, issue first.
- Fix = root cause, minimal patch, one finding one commit, marathon.
- No local SDK/toolchain installs; builds via GitHub Actions.
- Never commit secrets.
- Stale weather data must be labelled stale; local observation wins.
- Platform: Android 10+ (minSdk 29).
