# AutoApplyPersonal

Send a job link to your Telegram bot → the system opens the link, scrapes the
job description, tailors your resume's skills/summary to it, fills the
application form, and (after manual confirmation on first runs) submits. Every
successful submission appends a row to `data/applications.xlsx` and emails the
file to `sindhujamallappa@gmail.com`.

## What it does

1. Telegram message containing a URL → bot picks it up.
2. Playwright opens the link in a persistent Chromium profile (keeps your
   LinkedIn session alive across runs).
3. Detects the ATS — LinkedIn Easy Apply, Workday, Greenhouse, Lever, or generic.
4. Claude rewrites only the **Skills** and **Summary** sections of your master
   resume to match the JD (everything else verbatim), exports to PDF.
5. Form filler walks visible inputs, matches `name`/`label`/`placeholder` to
   `profile.yaml`, uploads the tailored PDF.
6. If any required field has no answer in `profile.yaml`, the run pauses, you
   get an email with the missing fields + screenshot + a `job_id`. Finish in
   the open browser tab, then reply `/done <job_id>` in Telegram.
7. On success (manual or auto), append to `data/applications.xlsx` and email
   the updated tracker.

## One-time setup

### 1. Telegram bot
DM `@BotFather` → `/newbot` → save the token.
DM `@userinfobot` to get your own numeric chat ID (used as `OWNER_CHAT_ID` to
lock the bot to you).

### 2. Anthropic API key
console.anthropic.com → API Keys → create. Used for resume tailoring with
prompt caching (master resume is cached, so each application pays ~0.1x for
that portion).

### 3. Gmail App Password
Google Account → Security → 2-Step Verification (must be on) → App Passwords →
create one for "Mail". The 16-char value goes in `.env`, **never your real
Gmail password**.

### 4. Install
```bash
pip install -r requirements.txt
playwright install chromium

# system deps (Ubuntu/Debian)
sudo apt install -y pandoc libpango-1.0-0 libpangoft2-1.0-0 libcairo2 libgdk-pixbuf-2.0-0
```

### 5. Drop in your resume and fill the profile
- Put your master resume at `resume_master.docx` in the project root.
- Fill `profile.yaml` — name, contact, address, links, work auth answers,
  salary expectations, etc. Anything blank here will trigger the
  missing-info email when a form asks for it.

### 6. Seed the Chrome profile
Run once to log into LinkedIn (and any ATSes where you have an account). The
session persists at `data/chrome_profile/`:
```bash
python navigator.py --setup
```

### 7. Configure `.env`
```bash
cp .env.example .env
# Fill in TELEGRAM_BOT_TOKEN, OWNER_CHAT_ID, ANTHROPIC_API_KEY,
# GMAIL_ADDRESS, GMAIL_APP_PASSWORD
```

### 8. Start the bot
```bash
python bot.py
```
DM your bot. `/ping` should reply `pong`.

## Telegram commands

| Command          | What it does                                                |
|------------------|-------------------------------------------------------------|
| any URL          | Apply for that job (LinkedIn, Greenhouse, Lever, Workday, generic) |
| `/ping`          | Health check                                                |
| `/done <job_id>` | Mark a paused job as manually submitted; logs row + emails tracker |
| `/report`        | Re-send the latest tracker xlsx                             |

## Auto-submit

By default, every successful fill stops at "ready to submit" for you to
review and submit manually. Once you trust a particular ATS, flip the flag
in `profile.yaml`:
```yaml
ats:
  greenhouse:
    auto_submit: true
```
Recommend doing this only after 2–3 successful manual submits on that ATS.

## Verification plan

In order from easiest to hardest:
1. `/ping` → `pong`.
2. `python -c "import emailer; emailer.send_test()"` → check inbox at
   sindhujamallappa@gmail.com.
3. Dry-run tailoring: save a JD to `sample_jd.txt`, run
   `python tailor.py sample_jd.txt`, eyeball the generated md/pdf in
   `data/tailored_resumes/`.
4. Send a Greenhouse link to the bot (simplest forms). Verify fill,
   `/done <id>`, tracker email.
5. Send a LinkedIn Easy Apply link. The handler walks to the Review step.
6. Test the missing-info flow: remove `phone` from `profile.yaml`, trigger an
   apply, confirm the email arrives.
7. Flip `auto_submit: true` for ATSes you trust.

## Layout

```
bot.py                  # Telegram entry point
navigator.py            # Playwright + ATS detection + JD extraction
tailor.py               # Resume tailoring via Claude (prompt-cached)
filler.py               # Dispatches to per-ATS handler
handlers/
  linkedin.py           # Easy Apply walker
  workday.py / greenhouse.py / lever.py / generic.py
resume.py               # docx → md → pdf conversion
tracker.py              # appends to xlsx, triggers tracker email
emailer.py              # Gmail SMTP
config.py               # Loads .env + profile.yaml
profile.yaml            # Your personal info (fill this in)
resume_master.docx      # Your master resume (drop here)
data/
  applications.xlsx     # tracker (auto-created)
  tailored_resumes/     # generated PDFs
  chrome_profile/       # persistent browser profile
  screenshots/          # missing-info screenshots
  state/paused.json     # paused jobs awaiting /done
```

## Limitations (v1)

- **No CAPTCHA solving** — if one appears, the browser pauses; you solve it
  by hand in the open tab.
- **No account creation** — ATSes that require a sign-up first (most Workday
  instances) are flagged as `failed: requires_account`.
- **No resume fabrication** — Claude only re-orders/re-words existing skills
  and summary. It will not add experience that isn't in your master resume.
- **LinkedIn anti-bot risk** — even with your session, rapid scripted
  navigation can trigger checkpoints. The bot uses a headed (visible)
  browser and pauses between steps to look human-ish, but you may
  occasionally need to solve a challenge by hand.
