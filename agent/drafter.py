"""
agent/drafter.py
Prompt B — Application drafter (on-demand).
Triggered by "apply to #N" command from Telegram.
Produces: tailored resume, cover letter, application_info.txt
"""

import os
import re
import json
from datetime import datetime
from pathlib import Path
import asyncio
from tools.tinyfish import fetch_page
from tools.llm import chat
from notifier.telegram import TelegramNotifier


RESUME_TAILOR_PROMPT = """You are an expert resume writer helping a candidate tailor their resume for a specific job.

Rules:
- Mirror the JD's language and emphasized skills in the resume bullets
- DO NOT invent experience — keep all bullets truthful
- Strengthen existing bullet points with specific metrics/outcomes where reasonable
- Add or emphasize skills from the JD that the candidate genuinely has
- Output clean Markdown with standard resume sections
- Be concise — one page worth of content

Output ONLY the resume content in Markdown. No preamble."""


COVER_LETTER_PROMPT = """You are an expert cover letter writer.

Rules:
- Open with the SPECIFIC reason this role fits the candidate (not generic)
- Two short paragraphs: relevant experience, then why this company specifically
- Close with a clear, confident ask (interview, call, etc.)
- Keep it to one page (250–350 words)
- Professional but not robotic — show genuine enthusiasm
- DO NOT mention skills or experience the candidate doesn't have

Output ONLY the cover letter in Markdown. No preamble."""


MATCH_REPORT_PROMPT = """You are a career strategist. Analyze the intersection between the candidate's resume and the job description.

Output a structured Markdown report highlighting:
1. **Strong Matches:** What the candidate has that perfectly aligns.
2. **Missing/Weak Skills:** What the JD asks for that the candidate lacks.
3. **Interview Strategy:** 2-3 specific talking points the candidate should use to bridge those gaps (e.g., "When asked about X, mention your experience with Y").

Keep it concise, actionable, and formatted in Markdown. No preamble."""


EXTRACT_APP_INFO_PROMPT = """You are an information extractor.
From the given job description page, extract:
1. The direct application URL or email
2. Any hiring manager or recruiter name mentioned
3. Any "for questions, contact X" line
4. Job reference number or ID (if any)

Return a JSON object:
{
  "application_url": "...",
  "application_email": "...",
  "hiring_contact": "...",
  "contact_note": "...",
  "job_id": "..."
}
Use null for fields not found."""


def sanitize_company_name(name: str) -> str:
    """Convert company name to safe folder name."""
    return re.sub(r'[^a-zA-Z0-9_-]', '-', name.lower().strip())


def markdown_to_pdf(md_text: str, output_path: str):
    """Convert markdown to PDF using Playwright."""
    import markdown
    from playwright.sync_api import sync_playwright

    html_content = markdown.markdown(md_text, extensions=['tables', 'fenced_code'])
    # Add some basic CSS for the resume
    full_html = f\"\"\"
    <!DOCTYPE html>
    <html>
    <head>
        <style>
            body {{ font-family: 'Helvetica Neue', Helvetica, Arial, sans-serif; line-height: 1.5; color: #333; max-width: 800px; margin: 0 auto; padding: 20px; }}
            h1, h2, h3 {{ color: #222; margin-top: 1em; margin-bottom: 0.5em; }}
            h1 {{ font-size: 24px; border-bottom: 2px solid #333; padding-bottom: 5px; }}
            h2 {{ font-size: 18px; border-bottom: 1px solid #ccc; padding-bottom: 5px; }}
            p, li {{ font-size: 14px; margin-bottom: 8px; }}
            ul {{ padding-left: 20px; }}
        </style>
    </head>
    <body>
        {html_content}
    </body>
    </html>
    \"\"\"
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page()
            page.set_content(full_html)
            page.pdf(path=output_path, format="A4", margin={"top": "1cm", "bottom": "1cm", "left": "1cm", "right": "1cm"})
            browser.close()
    except Exception as e:
        print(f"[Drafter] PDF compilation failed: {e}")


def get_output_dir(company_name: str, base_dir: str = "~/job-applications") -> Path:
    """Create and return output directory for this application."""
    date_str = datetime.now().strftime("%Y-%m-%d")
    safe_name = sanitize_company_name(company_name)
    folder = Path(base_dir).expanduser() / f"{safe_name}-{date_str}"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def draft_application(role: dict, resume_text: str, config: dict) -> dict:
    """
    Prompt B core logic:
    1. Fetch full JD via TinyFish
    2. Tailor resume bullets
    3. Draft cover letter
    4. Extract application info
    5. Save all files to output folder
    """
    role_url = role.get("application_url") or role.get("source_url", "")
    company = role.get("company", "company")
    title = role.get("title", "role")

    print(f"\n[Drafter] Drafting application for: {title} @ {company}")
    print(f"[Drafter] JD URL: {role_url}")

    # Step 1: Fetch full JD
    print("[Drafter] Fetching full job description...")
    jd_content = fetch_page(role_url, config) if role_url else ""
    if not jd_content:
        jd_content = f"Title: {title}\nCompany: {company}\nStack: {role.get('stack', '')}"
        print("[Drafter] ⚠ Could not fetch JD, using cached listing data.")

    user_context = f"""Candidate Resume:
{resume_text}

---
Job Title: {title}
Company: {company}
Job Description:
{jd_content[:7000]}
"""

    # Step 2: Tailor resume
    print("[Drafter] Tailoring resume...")
    tailored_resume = chat(RESUME_TAILOR_PROMPT, user_context, config, temperature=0.4)

    # Step 3: Draft cover letter
    print("[Drafter] Writing cover letter...")
    cover_letter = chat(COVER_LETTER_PROMPT, user_context, config, temperature=0.5)

    # Step 4: Generate Match Report & Strategy
    print("[Drafter] Analyzing match and building interview strategy...")
    match_report = chat(MATCH_REPORT_PROMPT, user_context, config, temperature=0.3)

    # Step 5: Extract application info
    print("[Drafter] Extracting application info...")
    from tools.llm import chat_json
    app_info = chat_json(EXTRACT_APP_INFO_PROMPT, jd_content[:4000], config) or {}

    # Step 6: Save to files
    output_dir = get_output_dir(company, config.get("output_dir", "~/job-applications"))
    safe_company = sanitize_company_name(company)

    resume_path = output_dir / f"resume_{safe_company}.md"
    resume_pdf_path = output_dir / f"resume_{safe_company}.pdf"
    cover_path  = output_dir / f"cover_letter_{safe_company}.md"
    report_path = output_dir / f"match_report_{safe_company}.md"
    info_path   = output_dir / "application_info.txt"
    meta_path   = output_dir / "job_meta.json"

    # Write resume
    if tailored_resume:
        resume_path.write_text(tailored_resume)
        print(f"[Drafter] ✅ Resume saved: {resume_path}")
        print("[Drafter] Compiling PDF resume...")
        markdown_to_pdf(tailored_resume, str(resume_pdf_path))
    else:
        print("[Drafter] ⚠ Resume generation failed.")

    # Write Match Report
    if match_report:
        report_path.write_text(match_report)
        print(f"[Drafter] ✅ Match Report saved: {report_path}")

    # Write cover letter
    if cover_letter:
        cover_path.write_text(cover_letter)
        print(f"[Drafter] ✅ Cover letter saved: {cover_path}")
    else:
        print("[Drafter] ⚠ Cover letter generation failed.")

    # Write application info
    info_lines = [
        f"Role: {title}",
        f"Company: {company}",
        f"Date: {datetime.now().strftime('%Y-%m-%d')}",
        f"JD URL: {role_url}",
        "",
        f"Application URL: {app_info.get('application_url', 'Not found')}",
        f"Application Email: {app_info.get('application_email', 'Not found')}",
        f"Hiring Contact: {app_info.get('hiring_contact', 'Not found')}",
        f"Contact Note: {app_info.get('contact_note', 'Not found')}",
        f"Job ID: {app_info.get('job_id', 'Not found')}",
        "",
        "⚠ Review all files before submitting. You submit manually.",
    ]
    info_path.write_text("\n".join(info_lines))
    print(f"[Drafter] ✅ Application info saved: {info_path}")

    # Write metadata for tracking
    meta_path.write_text(json.dumps({
        "role": role,
        "drafted_at": datetime.now().isoformat(),
        "output_dir": str(output_dir),
    }, indent=2))

    return {
        "output_dir": str(output_dir),
        "resume_path": str(resume_path),
        "resume_pdf_path": str(resume_pdf_path),
        "cover_letter_path": str(cover_path),
        "report_path": str(report_path),
        "info_path": str(info_path),
        "company": company,
        "title": title,
    }


def notify_draft_ready(draft_result: dict, config: dict):
    """Send Telegram notification with tailored CV + apply link directly in chat."""
    notifier = TelegramNotifier(config)
    company = draft_result["company"]
    title = draft_result["title"]
    safe_company = sanitize_company_name(company)

    # Header message
    notifier.send(
        f"✅ *Application draft ready!*\n\n"
        f"*{title}* @ *{company}*\n\n"
        f"📎 Your tailored CV and cover letter are below.\n"
        f"👇 Just copy and apply!"
    )

    # Send tailored resume inline
    resume_path = draft_result.get("resume_path", "")
    if resume_path:
        from pathlib import Path
        resume_text = Path(resume_path).read_text() if Path(resume_path).exists() else ""
        if resume_text:
            # Telegram max message = 4096 chars; split if needed
            header = f"📄 *TAILORED RESUME — {title} @ {company}*\n\n"
            body = f"```\n{resume_text[:3800]}\n```"
            notifier.send(header + body)

    # Send cover letter inline
    cover_path = draft_result.get("cover_letter_path", "")
    if cover_path:
        from pathlib import Path
        cover_text = Path(cover_path).read_text() if Path(cover_path).exists() else ""
        if cover_text:
            header = f"✉️ *COVER LETTER — {title} @ {company}*\n\n"
            body = f"```\n{cover_text[:3800]}\n```"
            notifier.send(header + body)

    # Send apply info + direct link
    info_path = draft_result.get("info_path", "")
    if info_path:
        from pathlib import Path
        info_text = Path(info_path).read_text() if Path(info_path).exists() else ""
        if info_text:
            notifier.send(f"🔗 *APPLICATION INFO*\n\n```\n{info_text}\n```")

    # Send Match Report summary
    report_path = draft_result.get("report_path", "")
    if report_path:
        from pathlib import Path
        report_text = Path(report_path).read_text() if Path(report_path).exists() else ""
        if report_text:
            notifier.send(f"📊 *MATCH REPORT & STRATEGY*\n\n{report_text[:3800]}")

    # Add Autofill button & Practice button to the final message
    autofill_btn = {"text": "⚡ Auto-Fill Form", "callback_data": f"autofill_{safe_company}"}
    practice_btn = {"text": "🎤 Practice Interview", "callback_data": f"practice_{safe_company}"}
    
    notifier.send_with_buttons(
        "👆 Review the above, then tap the apply URL or use Auto-Fill. You can also practice your interview! 🚀",
        buttons=[[autofill_btn, practice_btn]]
    )


