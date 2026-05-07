"""
agent/autofill.py
Launches a local browser to partially auto-fill job applications.
Usage: python -m agent.autofill <company_name_safe>
"""

import sys
import yaml
import json
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

def load_profile():
    path = Path("config/profile.yaml")
    if not path.exists():
        print("Profile not found at config/profile.yaml")
        return {}
    with open(path, "r") as f:
        return yaml.safe_load(f)

def get_role_url(safe_company: str):
    path = Path("output/.last_scan.json")
    if not path.exists():
        return None
    with open(path) as f:
        data = json.load(f)
    for role in data.values():
        import re
        c_safe = re.sub(r'[^a-zA-Z0-9_-]', '-', role.get("company", "").lower().strip())
        if c_safe == safe_company:
            return role.get("application_url") or role.get("source_url")
    return None

def find_resume_pdf(safe_company: str):
    base_dir = Path.home() / "job-applications"
    if not base_dir.exists():
        return None
    
    # Find newest folder matching this company
    candidates = list(base_dir.glob(f"{safe_company}-*"))
    if not candidates:
        return None
        
    candidates.sort(reverse=True) # newest first
    folder = candidates[0]
    
    pdf = folder / f"resume_{safe_company}.pdf"
    if pdf.exists():
        return str(pdf)
    return None

def run_autofill(safe_company: str):
    profile = load_profile()
    if not profile:
        print("No profile data. Exiting.")
        return
        
    url = get_role_url(safe_company)
    if not url:
        print(f"Could not find URL for {safe_company}")
        return
        
    resume_path = find_resume_pdf(safe_company)
    print(f"URL: {url}")
    print(f"Resume: {resume_path}")
    
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        context = browser.new_context()
        page = context.new_page()
        
        page.goto(url)
        print("Page loaded. Waiting a few seconds for form rendering...")
        page.wait_for_timeout(3000)
        
        info = profile.get("personal_info", {})
        links = profile.get("links", {})
        
        # Super basic heuristic form filling (Greenhouse/Lever/Standard formats)
        
        # 1. First Name / Last Name or Full Name
        try:
            # Full Name
            page.locator('input[name*="name" i], input[id*="name" i]').first.fill(f"{info.get('first_name')} {info.get('last_name')}", timeout=1000)
        except:
            pass
            
        try:
            # Split names
            page.locator('input[name*="first" i]').first.fill(info.get('first_name', ''), timeout=1000)
            page.locator('input[name*="last" i]').first.fill(info.get('last_name', ''), timeout=1000)
        except:
            pass
            
        # 2. Email
        try:
            page.locator('input[type="email" i], input[name*="email" i]').first.fill(info.get('email', ''), timeout=1000)
        except:
            pass
            
        # 3. Phone
        try:
            page.locator('input[type="tel" i], input[name*="phone" i]').first.fill(info.get('phone', ''), timeout=1000)
        except:
            pass
            
        # 4. Links
        try:
            page.locator('input[name*="linkedin" i], input[name*="urls[LinkedIn]" i]').first.fill(links.get('linkedin', ''), timeout=1000)
        except: pass
        try:
            page.locator('input[name*="github" i], input[name*="urls[GitHub]" i]').first.fill(links.get('github', ''), timeout=1000)
        except: pass
        try:
            page.locator('input[name*="portfolio" i], input[name*="website" i]').first.fill(links.get('portfolio', ''), timeout=1000)
        except: pass
        
        # Upload resume if possible
        if resume_path:
            try:
                page.locator('input[type="file" i]').first.set_input_files(resume_path, timeout=1000)
                print("Uploaded resume.")
            except:
                print("Could not find file input for resume.")
        
        print("Autofill heuristics applied. Please complete the remaining fields and submit.")
        print("Browser will close automatically when you close the window.")
        
        # Keep alive until user closes the window
        try:
            while not page.is_closed():
                page.wait_for_timeout(1000)
        except:
            pass

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python autofill.py <safe_company_name>")
        sys.exit(1)
    run_autofill(sys.argv[1])
