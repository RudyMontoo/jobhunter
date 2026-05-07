# InternHunter Pro 🎯

**24/7 autonomous internship agent** — scans Internshala, LinkedIn, Unstop & AngelList every morning, scores roles against your resume, tailors your CV, and Telegrams you the top matches. One reply to get a ready-to-send application.

## Architecture

```
internhunter/
├── main.py                    # CLI entry point
├── config/
│   ├── config.yaml            # API keys + preferences
│   └── resume.txt             # Your base resume (plain text)
├── agent/
│   ├── scanner.py             # TinyFish search + extract roles
│   ├── scorer.py              # LLM scores each role 0-100
│   └── tailor.py              # LLM tailors CV + cover letter
├── tools/
│   ├── tinyfish.py            # TinyFish Search + Fetch API
│   └── llm.py                 # OpenRouter (Llama 3.3 70B, free)
├── notifier/telegram.py       # Send digest + handle commands
├── scheduler/runner.py        # Cron 9AM IST + command poller
├── prompts/                   # System prompts (editable)
└── output/                    # Tailored CVs per company
```

## Setup (5 minutes)

```bash
unzip internhunter.zip && cd internhunter
pip install httpx pyyaml schedule pytz

# Fill in 4 keys in config/config.yaml
# Clean up config/resume.txt

python main.py --check       # validate keys
python main.py --scan-now    # test scan
python main.py               # start 24/7 agent
```

## Telegram Commands

| Command | What it does |
|---------|-------------|
| `apply N` | Tailor CV + cover letter for role #N, send docs |
| `scan now` | Trigger immediate scan |
| `status` | Resend today's top roles |
| `help` | Show all commands |

## API Keys Needed (all free)

- **TinyFish**: tinyfish.ai — Search + Fetch (launched May 2026)
- **OpenRouter**: openrouter.ai — Llama 3.3 70B free tier
- **Telegram Bot**: @BotFather → /newbot

## Important

This agent **never auto-applies**. It prepares your documents and sends the apply link — you click apply manually. Fully-automated ATS submissions get flagged.
