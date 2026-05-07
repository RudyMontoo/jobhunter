"""agent/tailor.py — tailors CV + cover letter for a specific role, exports MD + PDF"""
import yaml
import logging
import subprocess
from pathlib import Path
from datetime import date
from tools import tinyfish, llm

logger = logging.getLogger(__name__)

BASE = Path(__file__).parent.parent
with open(BASE / "config/config.yaml") as f:
    CFG = yaml.safe_load(f)

with open(BASE / "config/resume.txt") as f:
    RESUME = f.read()

with open(BASE / "prompts/prompt_c_tailor.txt") as f:
    TAILOR_PROMPT = f.read()

OUTPUT_DIR = BASE / "output"
OUTPUT_DIR.mkdir(exist_ok=True)


def _slug(text: str) -> str:
    import re
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:40]


def _md_to_pdf(md_path: Path, pdf_path: Path):
    """Convert markdown to PDF using pandoc if available, else skip."""
    try:
        subprocess.run(
            ["pandoc", str(md_path), "-o", str(pdf_path),
             "--pdf-engine=xelatex",
             "-V", "geometry:margin=2cm",
             "-V", "fontsize=11pt"],
            check=True, capture_output=True, timeout=30
        )
        logger.info(f"PDF generated: {pdf_path.name}")
    except (subprocess.CalledProcessError, FileNotFoundError) as e:
        logger.warning(f"PDF generation skipped (pandoc not available): {e}")


def tailor_for_role(role: dict) -> dict:
    """
    Fetch full JD, tailor resume + cover letter, save MD + PDF.
    Returns dict with output file paths.
    """
    title   = role.get("title", "role")
    company = role.get("company", "company")
    url     = role.get("apply_url", "")

    # Fetch full JD text
    jd_text = role.get("description_snippet", "")
    if url:
        try:
            full_page = tinyfish.fetch(url)
            if full_page and len(full_page) > 200:
                jd_text = full_page[:5000]
        except Exception as e:
            logger.warning(f"Could not fetch full JD: {e}")

    # Ask LLM to tailor
    result = llm.chat_json(
        system=TAILOR_PROMPT,
        user=f"BASE RESUME:\n{RESUME}\n\nJOB DESCRIPTION:\nTitle: {title}\nCompany: {company}\n\n{jd_text}"
    )

    # Save outputs
    folder_name = f"{_slug(company)}-{date.today().isoformat()}"
    folder = OUTPUT_DIR / folder_name
    folder.mkdir(exist_ok=True)

    resume_md  = folder / f"resume_{_slug(company)}.md"
    cover_md   = folder / f"cover_{_slug(company)}.md"
    resume_pdf = folder / f"resume_{_slug(company)}.pdf"
    cover_pdf  = folder / f"cover_{_slug(company)}.pdf"
    info_file  = folder / "application_info.txt"

    resume_md.write_text(result.get("tailored_resume_md", ""), encoding="utf-8")
    cover_md.write_text(result.get("cover_letter_md", ""), encoding="utf-8")

    _md_to_pdf(resume_md, resume_pdf)
    _md_to_pdf(cover_md, cover_pdf)

    info_file.write_text(
        f"Title: {title}\nCompany: {company}\nApply URL: {url}\n"
        f"Score: {role.get('score', 'N/A')}\n"
        f"Highlight: {role.get('highlight', '')}\n"
        f"Changes: {result.get('changes_summary', '')}\n"
        f"Keywords injected: {', '.join(result.get('keywords_injected', []))}\n",
        encoding="utf-8"
    )

    logger.info(f"Tailored docs saved to output/{folder_name}/")
    return {
        "folder": str(folder),
        "resume_md": str(resume_md),
        "cover_md": str(cover_md),
        "resume_pdf": str(resume_pdf) if resume_pdf.exists() else None,
        "cover_pdf": str(cover_pdf) if cover_pdf.exists() else None,
    }
