# InternHunter Pro — Usage Guide

Welcome to InternHunter Pro! This agent runs 24/7 in the background, constantly scanning the best internship boards (Internshala, Wellfound, Unstop, LinkedIn, YC) and sending the best matches directly to your Telegram.

Here is exactly how to use it, step-by-step.

---

## 📱 1. Daily Usage (Telegram)

The entire application is designed to be controlled from your Telegram app. You never need to open the terminal unless you are changing configuration.

### Automated Scans
The agent automatically scans for new internships at **9:00 AM, 2:00 PM, and 8:00 PM IST** every single day. 
- If it finds roles matching your resume with a score of 55/100 or higher, you will get a Telegram message with a list of "Job Cards".
- At **8:00 AM IST**, you will get a daily "Health Ping" just to let you know the bot is alive and running.

### How to Apply (One-Click)
Underneath every job card sent to your Telegram, you will see a button like `🚀 Apply to #1`.
1. Tap the **`🚀 Apply to #1`** button.
2. The bot will reply with `⏳ Drafting application...`
3. Within 1–2 minutes, the bot will send you:
   - A **tailored version of your resume** (rewritten to highlight skills mentioned in the specific job description).
   - A **custom cover letter** written specifically for that company.
   - The **application link** and any contact emails extracted from the page.
4. Review the text, click the application link, paste your details, and submit!

### Manual Commands
You can message the bot at any time:
- **`scan now`**: Forces the bot to do a full search right now (takes about 5-10 minutes).
- **`today`** (or **`status`**): Re-sends the list of the top roles found during the last scan.
- **`apply 1`**: Does the exact same thing as tapping the inline button for role #1.
- **`help`**: Shows a list of commands.

---

## ⚙️ 2. Configuration & Customization

If you want to change what kind of jobs the bot looks for, you can edit the files in the `config/` folder.

### Changing Search Queries (`config/search_queries.txt`)
This file tells the bot what to type into the search engine.
- Open `config/search_queries.txt`
- You can add or remove search lines.
- Example: `site:internshala.com internship frontend developer React 2026`

### Updating Your Resume (`config/resume.txt`)
The bot uses this file to score jobs and write cover letters.
- If you learn a new skill or do a new project, open `config/resume.txt` and add it!
- The bot will automatically use the updated resume on the next scan.

### Advanced Settings (`config/config.yaml`)
- **`min_score`**: Currently `55`. If you only want the *absolute best* matches, increase this to `75` or `80`.
- **`top_n_results`**: Currently `8`. The bot will send you the top 8 roles per scan.
- **`scan_time`**: You can add or change the scheduled times.

---

## 💻 3. Managing the Background Service (Terminal)

The bot runs in the background. If you restart your computer or the process gets killed, here is how you manage it from your terminal inside the `/home/rudra/dev/playground/jobhunter` folder.

**To start the bot manually in the background (if it stopped):**
```bash
nohup python3 -u main.py > logs/agent.log 2>&1 &
```

**To test the bot without Telegram (manual scan in terminal):**
```bash
python3 main.py --scan-now
```

**To check the bot's logs (see what it's currently doing):**
```bash
tail -f logs/agent.log
```

*(Note: There is also an install script `scripts/install_service.sh` which can install the bot as a system service so it runs even if you reboot, but it requires running with `sudo` password).*
