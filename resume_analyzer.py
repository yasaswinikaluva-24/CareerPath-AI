import re
import ai_chat
import prompts
import config
import utils


def parse_ats_score(feedback_text):
    """
    Extracts a numeric ATS Compatibility Score (0-100) from evaluation markdown.
    Returns None if no valid score is found.
    """
    if not feedback_text or not isinstance(feedback_text, str):
        return None

    match = re.search(
        r"(?:ATS\s*Compatibility\s*Score|ATS\s*Score|Compatibility\s*Score|Score)\*{0,2}\s*[:\-–]?\s*\*{0,2}\s*(\d{1,3})\s*(?:/\s*100|%)?",
        feedback_text,
        re.IGNORECASE,
    )
    if match:
        val = int(match.group(1))
        if 0 <= val <= 100:
            return val
    return None

def analyze_resume_ats(target_career, resume_file):
    """
    Parses PDF resume, extracts text, and evaluates against target career.
    
    Returns structured markdown dictionary with ATS score, strengths, weaknesses, missing keywords, and suggestions.
    """
    resume_text = utils.extract_text_from_pdf(resume_file)
    if "Error" in resume_text or not resume_text.strip():
        return f"Error: Could not extract text from the resume. Please ensure it is a valid, uncorrupted PDF file."
        
    user_prompt = prompts.RESUME_ANALYZER_PROMPT.format(
        target_career=target_career,
        resume_text=resume_text
    )
    
    try:
        client = ai_chat.get_ai_client()
        response = client.chat.completions.create(
            model=config.MODEL_NAME,
            messages=[
                {"role": "system", "content": "You are a senior recruiter and ATS algorithm validator."},
                {"role": "user", "content": user_prompt}
            ],
            temperature=0.4
        )
        return response.choices[0].message.content
    except Exception as e:
        return f"Error: Unable to reach the AI ATS evaluator ({type(e).__name__}). Please check your internet connection and OPENROUTER_API_KEY."

def generate_tailored_cover_letter(target_career, job_description, resume_file):
    """
    Extracts text from PDF resume and prompts Gemini to write a tailored cover letter based on target job description.
    """
    resume_text = utils.extract_text_from_pdf(resume_file)
    if "Error" in resume_text or not resume_text.strip():
        return "Error: Could not extract text from the resume. Please ensure it is a valid, uncorrupted PDF file."
        
    prompt = f"""
    You are an expert career advisor and professional copywriter.
    Write a highly tailored, compelling, and professional cover letter (under 400 words) for a candidate applying for the role of {target_career}.
    
    Here is the Target Job Description:
    \"\"\"{job_description}\"\"\"
    
    Here is the Candidate's Resume details:
    \"\"\"{resume_text}\"\"\"
    
    The cover letter should:
    1. Align the candidate's skills and experiences from their resume to the key requirements of the job description.
    2. Highlight how they can bridge any skill gaps (showing enthusiasm and transferability).
    3. Be written in a polished, engaging tone, formatted with placeholder fields for [Recruiter Name], [Company Name], and [Date].
    
    Output ONLY the completed cover letter in clean markdown format. Do NOT wrap the output in markdown code blocks.
    """
    
    try:
        client = ai_chat.get_ai_client()
        response = client.chat.completions.create(
            model=config.MODEL_NAME,
            messages=[
                {"role": "system", "content": "You are a professional cover letter writer and recruiter advisor."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.5
        )
        return response.choices[0].message.content
    except Exception as e:
        return f"Error: Unable to reach the AI service ({type(e).__name__}). Please check your internet connection and OPENROUTER_API_KEY."

