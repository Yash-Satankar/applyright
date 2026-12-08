# Applyright

A Claude skill that applies to jobs for you the careful way: it reads the job description, fit-checks it, tailors **your** resume (one page, JD keywords in bold), verifies nothing was invented, then fills the application form in the browser with your own saved answers after you approve.

## What it does
- Tailors from a locked `profile.json` built from your real resume. It can reorder and re-emphasise, and it can reword bullets, but only using facts and numbers already in your profile. Anything else fails the build.
- Reports keyword gaps honestly instead of stuffing in tools you have not used.
- Checks the PDF the way an ATS parses it: one page, sections in order, email and phone extractable.
- Applies through Claude's browser tools. It stops for CAPTCHAs, passwords and OTPs and never submits without your yes.

## Install (about a minute)
1. In Claude, open **Plugins** and click **Add > Add marketplace**.
2. Paste `https://github.com/Yash-Satankar/applyright` (or `Yash-Satankar/applyright`) and confirm.
3. Find **applyright** in the list and install it.
4. Start a new chat and say: **"set up applyright"**.

Fallbacks: **Add > Upload plugin** with a zip of this repository, or zip the `skills/applyright` folder as `applyright.skill` and add it under Skills (if your organization allows custom skills). Menu names can differ slightly between apps.

## Setup
1. Create a working folder for your own files (profile, answers, resumes). Personal data lives there, never in the installed plugin.
2. Ask Claude: "set up applyright". It reads your resume (and what Claude already knows about you, if memory is on), drafts `profile.json`, an answers bank and your preferences, and asks you to confirm every line.
3. Give it a job link: "apply to this".

Requirements: Python 3 with `pypdf`, and Chrome or Edge for PDF rendering (set `CHROME_PATH` if it is not found).

## Privacy
Your profile, answers, preferences, applied log, job configs and PDFs hold personal data. They are in `.gitignore`; keep them out of any public repository.

## Limits
- Portals change; some block automation. Claude hands over at logins and CAPTCHAs.
- Use it for well-matched roles. It is not a mass-apply bot.

MIT licensed.
