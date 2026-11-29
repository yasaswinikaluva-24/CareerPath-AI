from fpdf import FPDF
import datetime
import utils

class CareerReportPDF(FPDF):
    def header(self):
        self.set_fill_color(11, 15, 25) # Dark theme matching UI
        self.rect(0, 0, 210, 297, 'F')
        
        self.set_font("Helvetica", "B", 14)
        self.set_text_color(59, 130, 246) # Slate blue
        self.cell(0, 10, "CAREERPATH AI - PROFESSIONAL BRIEFING", 0, 1, "C")
        
        # Purple header line
        self.set_draw_color(147, 51, 234)
        self.set_line_width(0.5)
        self.line(10, 20, 200, 20)
        self.ln(10)
        
    def footer(self):
        self.set_y(-15)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(156, 163, 175)
        self.line(10, 280, 200, 280)
        self.cell(0, 10, f"Generated on {datetime.date.today().strftime('%Y-%m-%d')} | Confidential Page {self.page_no()}", 0, 0, "C")

def _format_courses_for_pdf(courses, need_skills):
    """Formats course recommendations (list of dicts, dict of lists, or string) into clean text for PDF."""
    if isinstance(courses, list) and courses:
        lines = []
        for c in courses:
            if isinstance(c, dict):
                title = c.get("title", "Course")
                platform = c.get("platform", "")
                instructor = c.get("instructor", "")
                link = c.get("link", "")
                header = f"- [{platform}] {title}" if platform else f"- {title}"
                if instructor:
                    header += f" ({instructor})"
                lines.append(header)
                if link:
                    lines.append(f"  Link: {link}")
            else:
                lines.append(f"- {c}")
        return "\n".join(lines)
    if isinstance(courses, dict) and courses:
        lines = []
        for skill_item, course_list in courses.items():
            lines.append(f"* {skill_item}:")
            for c in course_list:
                lines.append(f"  - [{c.get('platform', '')}] {c.get('title', '')} ({c.get('link', '')})")
        return "\n".join(lines)
    if isinstance(courses, str) and courses.strip():
        return courses.strip()
    if need_skills:
        skill_courses = utils.get_recommendations_for_skills(need_skills)
        return _format_courses_for_pdf(skill_courses, [])
    return "No pending missing skills requiring additional courses."


def build_pdf_report(
    name,
    traits,
    skills,
    top_career,
    match_pct,
    gap,
    roadmap,
    courses,
    resume_ats=None,
    interview_score=None,
    readiness_data=None,
    roadmap_summary=None,
    is_pinned=False,
):
    """
    Constructs a detailed multi-page PDF career dossier using actual persisted user data.
    """
    pdf = CareerReportPDF()
    pdf.add_page()
    pdf.set_auto_page_break(auto=True, margin=20)
    
    # Title Block
    pdf.set_font("Helvetica", "B", 20)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(0, 12, f"Career Assessment Profile: {utils.clean_unicode(name)}", 0, 1, "L")
    pdf.ln(5)
    
    # Section 1: Personality Assessment
    pdf.set_font("Helvetica", "B", 12)
    pdf.set_text_color(96, 165, 250)
    pdf.cell(0, 8, "1. INDIVIDUAL PROFILE METRICS", 0, 1, "L")
    
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(243, 244, 246)
    pdf.cell(55, 6, f"Logical Thinking: {traits.get('logic', 5)}/10", 0, 0)
    pdf.cell(55, 6, f"Creativity Index: {traits.get('creativity', 5)}/10", 0, 0)
    pdf.cell(55, 6, f"Communication Level: {traits.get('communication', 5)}/10", 0, 1)
    
    pdf.multi_cell(0, 6, f"Current Skills Entered: {utils.clean_unicode(skills) if skills and skills.strip() else 'None entered yet'}")
    pdf.ln(6)
    
    # Section 2: Recommendations & Readiness Summary
    pdf.set_font("Helvetica", "B", 12)
    pdf.set_text_color(167, 139, 250)
    pdf.cell(0, 8, "2. TARGET TRACK & READINESS SUMMARY", 0, 1, "L")
    
    track_mode = "Pinned Target Track" if is_pinned else "Top Recommended Track"
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(0, 6, f"{track_mode}: {utils.clean_unicode(top_career)} | Match Score: {match_pct}%", 0, 1)

    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(243, 244, 246)
    if readiness_data:
        pdf.cell(0, 6, f"Career Readiness Index: {readiness_data.get('readiness_score', 0)}/100", 0, 1)
        bd = readiness_data.get("breakdown", {})
        pdf.cell(
            0,
            6,
            utils.clean_unicode(
                f"  - Role Fit: {bd.get('role_fit', {}).get('points', 0)}/25 | "
                f"Skills: {bd.get('skill_coverage', {}).get('points', 0)}/25 | "
                f"Roadmap: {bd.get('roadmap_execution', {}).get('points', 0)}/25"
            ),
            0,
            1,
        )

    ats_label = f"{int(round(resume_ats))}/100" if resume_ats is not None else "Not yet audited"
    int_label = f"{round(float(interview_score), 1)}/100" if interview_score is not None else "Not yet completed"
    pdf.cell(0, 6, f"Evaluated Resume ATS Score: {ats_label}", 0, 1)
    pdf.cell(0, 6, f"Evaluated Mock Interview Score: {int_label}", 0, 1)
    pdf.ln(6)
    
    # Section 3: Skill Gap Analysis
    pdf.set_font("Helvetica", "B", 12)
    pdf.set_text_color(244, 114, 182)
    pdf.cell(0, 8, "3. DETAILED SKILL GAP AUDIT", 0, 1, "L")
    
    already_skills = gap.get("already_have", [])
    need_skills = gap.get("need_to_learn", [])
    
    pdf.set_font("Helvetica", "B", 10)
    pdf.set_text_color(16, 185, 129)
    pdf.cell(0, 6, "Already Possessed Skills:", 0, 1)
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(243, 244, 246)
    pdf.multi_cell(0, 5, utils.clean_unicode(", ".join(already_skills)) if already_skills else "None recorded yet.")
    pdf.ln(2)
    
    pdf.set_font("Helvetica", "B", 10)
    pdf.set_text_color(239, 68, 68)
    pdf.cell(0, 6, "Missing Skills to Learn:", 0, 1)
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(243, 244, 246)
    pdf.multi_cell(0, 5, utils.clean_unicode(", ".join(need_skills)) if need_skills else "All required core skills acquired.")
    pdf.ln(6)
    
    # Section 4: Learning Curriculum
    pdf.set_font("Helvetica", "B", 12)
    pdf.set_text_color(96, 165, 250)
    pdf.cell(0, 8, "4. PERSONALIZED LEARNING ROADMAP", 0, 1, "L")
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(243, 244, 246)
    
    if roadmap_summary:
        pdf.cell(
            0,
            5,
            f"Progress: {roadmap_summary.get('completed_tasks', 0)} of {roadmap_summary.get('total_tasks', 0)} tasks completed ({roadmap_summary.get('progress_pct', 0)}%)",
            0,
            1,
        )
        pdf.ln(2)

    if roadmap and str(roadmap).strip():
        import roadmap as rm_module
        formatted_roadmap = rm_module.format_roadmap_for_text(roadmap)
        cleaned_roadmap = utils.clean_unicode(formatted_roadmap)
        pdf.multi_cell(0, 4.5, cleaned_roadmap)
    else:
        pdf.multi_cell(0, 4.5, "No personalized learning roadmap has been generated for this target career yet.")
    pdf.ln(6)
    
    # Section 5: Online Courses
    pdf.set_font("Helvetica", "B", 12)
    pdf.set_text_color(167, 139, 250)
    pdf.cell(0, 8, "5. RECOMMENDED EDUCATIONAL RESOURCES", 0, 1, "L")
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(156, 163, 175)
    
    cleaned_courses = utils.clean_unicode(_format_courses_for_pdf(courses, need_skills))
    pdf.multi_cell(0, 4.5, cleaned_courses)
    
    return bytes(pdf.output())
