"""
agent/interview.py
Handles interactive interview practice via Telegram.
"""

import json
from pathlib import Path
from tools.llm import chat

INTERVIEW_PROMPT = """You are a technical hiring manager conducting a mock interview for the candidate.
You are evaluating them based on their Resume and the Job Description provided in the context.

Rules:
1. Act as the interviewer. Be professional but strict.
2. In your first message, ask exactly ONE relevant technical or behavioral question based on the intersection of their resume and the JD.
3. For subsequent messages, provide brief, constructive feedback on their previous answer, and then ask the NEXT question.
4. Keep your responses short (under 150 words). This is a fast-paced chat.
5. If the candidate asks for a hint or to stop, assist them accordingly.

Here is the context:
"""

def get_session_file(company_name: str) -> Path:
    safe_name = company_name.replace(" ", "_").lower()
    path = Path.home() / "job-applications" / f"interview_session_{safe_name}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    return path

def load_session(company_name: str) -> list:
    path = get_session_file(company_name)
    if path.exists():
        try:
            return json.loads(path.read_text())
        except Exception:
            return []
    return []

def save_session(company_name: str, history: list):
    path = get_session_file(company_name)
    path.write_text(json.dumps(history, indent=2))

def start_interview(company_name: str, job_info: dict, resume_text: str, config: dict) -> str:
    """Initialize an interview session and get the first question."""
    history = []
    
    context = f"""
Candidate Resume:
{resume_text}

---
Job Title: {job_info.get('title', 'Unknown')}
Company: {company_name}
Stack: {job_info.get('stack', '')}
"""
    # The first prompt just sets the context and asks the LLM to begin
    prompt = INTERVIEW_PROMPT + context + "\n\nBegin the interview by asking your first question."
    
    response = chat(prompt, "", config, temperature=0.5)
    
    history.append({"role": "system", "content": INTERVIEW_PROMPT + context})
    history.append({"role": "assistant", "content": response})
    save_session(company_name, history)
    
    return response

def handle_interview_message(company_name: str, user_message: str, config: dict) -> str:
    """Handle an ongoing interview session."""
    history = load_session(company_name)
    if not history:
        return "⚠️ Session expired or not found. Please start a new practice session from the job card."
        
    history.append({"role": "user", "content": user_message})
    
    # We construct a linear prompt from the history since our chat() tool is a simple wrapper.
    # Alternatively, we format it as a script for the LLM.
    transcript = ""
    for msg in history:
        if msg["role"] == "system":
            transcript += f"[System Prompt]\n{msg['content']}\n\n"
        elif msg["role"] == "assistant":
            transcript += f"Interviewer: {msg['content']}\n\n"
        elif msg["role"] == "user":
            transcript += f"Candidate: {msg['content']}\n\n"
            
    prompt = transcript + "Interviewer: "
    
    response = chat(prompt, "Provide feedback and the next question.", config, temperature=0.5)
    
    history.append({"role": "assistant", "content": response})
    save_session(company_name, history)
    
    return response

def end_interview(company_name: str):
    """End the interview session and clear history."""
    path = get_session_file(company_name)
    if path.exists():
        path.unlink()
