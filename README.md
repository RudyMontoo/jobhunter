# 🎯 JobHunter Agent

An autonomous AI job-hunting agent. Runs daily at 9 AM IST, scans your target companies,
scores roles against your resume, and Telegrams you the top 5 matches. Reply "apply to #N"
to get a tailored resume + cover letter in seconds.

**You always submit manually. The agent does the grunt work.**

---

## Stack

| Component | Tool | Cost |
|-----------|------|------|
| Web search + page fetch | TinyFish Search & Fetch API | Free |
| LLM reasoning | OpenRouter (Llama 3.3 70B free) | Free |
| Notifications + commands | Telegram Bot | Free |
| Scheduler | Python `schedule` library | Free |
| **Total** | | **₹0/month** |

---

## Setup (15 minutes)

### Step 1 — Clone and install

```bash
git clone https://github.com/RudyMontoo/jobhunter
cd jobhunter
pip install -r requirements.txt
```

### Step 2 — Get a TinyFish API key

Go to [tinyfish.ai](https://tinyfish.ai) → Sign up → Copy API key.
No credit card. Generous free tier (launched May 4, 2026).

### Step 3 — Get an OpenRouter API key

Go to [openrouter.ai](https://openrouter.ai) → Sign up → Create API key.
No card needed. Uses `meta-llama/llama-3.3-70b-instruct:free` by default.

### Step 4 — Set up Telegram bot (optional but recommended)

1. Open Telegram → search `@BotFather`
2. Send `/newbot` → follow wizard → copy the bot token
3. Start a chat with your new bot
4. Get your chat ID: visit `https://api.telegram.org/bot<TOKEN>/getUpdates`
   after sending a message to the bot

### Step 5 — Configure

Edit `config/config.yaml`:
```yaml
tinyfish_api_key: "tf_..."
openrouter_api_key: "sk-or-..."
telegram_bot_token: "123456:ABC-..."
telegram_chat_id: "987654321"
```

Or use environment variables:
```bash
export TINYFISH_API_KEY="tf_..."
export OPENROUTER_API_KEY="sk-or-..."
export TELEGRAM_BOT_TOKEN="123456:ABC-..."
export TELEGRAM_CHAT_ID="987654321"
```

### Step 6 — Add your resume

Edit `config/resume.txt` with your actual resume in plain text.

### Step 7 — Add your target companies

Edit `config/companies.txt` — one careers page URL per line.
Aim for 15–30 companies you'd genuinely want offers from.

---

## Usage

```bash
# Validate config
python main.py --check

# Run a scan right now (test run)
python main.py --scan-now

# Start the full agent (daily schedule + Telegram commands)
python main.py

# Draft application for role #2 from last scan
python main.py --draft 2
```

## Telegram Commands

| Command | What it does |
|---------|-------------|
| `apply to #N` | Draft resume + cover letter for role #N |
| `scan now` | Trigger an immediate scan |
| `status` / `today` | Resend today's top roles |
| `help` | Show all commands |

---

## Output Structure

```
~/job-applications/
  razorpay-2026-05-06/
    resume_razorpay.md          ← Tailored resume
    cover_letter_razorpay.md    ← One-page cover letter
    application_info.txt        ← Apply URL, hiring contact, job ID
    job_meta.json               ← Raw role data + metadata
```

---

## Run on a Free VPS (24/7)

Oracle Cloud Free Tier gives you a permanent ARM VM:

```bash
# On your Oracle VM
git clone ... && cd jobhunter
pip install -r requirements.txt
# Set env vars, then:
nohup python main.py > logs/agent.log 2>&1 &
```

Or use `systemd` for auto-restart on reboot.

---

## Customization

**Fresher (0–2 YOE):** Add to config filters:
```yaml
filters:
  experience_years: "0-2"
  title_keywords: ["Software Engineer", "Backend Engineer", "SDE 1"]
```

**Remote-first roles:** Set `remote_only: true` in config.

**Senior (8+ YOE):** Update title keywords to Staff, Principal, Lead, Architect.

---

## What this is NOT

- ❌ Not auto-apply. You always review and submit manually.
- ❌ Not a recruiter replacement — conversations are still on you.
- ❌ Not magic — if your resume is weak, this surfaces that faster.

What it **is**: 30–45 minutes of daily grunt work collapsed to a 5-minute review.

---

## Project Structure

```
jobhunter/
├── main.py                    ← Entry point
├── requirements.txt
├── config/
│   ├── config.yaml            ← API keys, settings, filters
│   ├── companies.txt          ← Target careers page URLs
│   └── resume.txt             ← Your resume (plain text)
├── agent/
│   ├── scanner.py             ← Prompt A: daily scan logic
│   ├── drafter.py             ← Prompt B: application drafting
│   └── config_loader.py       ← Config loading + validation
├── tools/
│   ├── tinyfish.py            ← TinyFish Search & Fetch wrapper
│   └── llm.py                 ← OpenRouter LLM wrapper
├── notifier/
│   └── telegram.py            ← Telegram bot (send + poll)
├── scheduler/
│   └── runner.py              ← Cron scheduler + command handler
├── prompts/
│   ├── prompt_a_daily_scan.txt
│   └── prompt_b_application_drafter.txt
└── output/                    ← Generated files (gitignored)
```
# jobhunter
