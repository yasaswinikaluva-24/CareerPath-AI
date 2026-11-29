import career_engine

def is_skill_matched(required_skill, user_skills_list):
    """
    Checks if a required skill matches any skill in user's skills list.
    Supports exact, substring, case-insensitive, and alias matching.
    """
    r = required_skill.strip().lower()
    for u in user_skills_list:
        u_clean = u.strip().lower()
        if not u_clean:
            continue
        # Exact match
        if r == u_clean:
            return True
        # Substring / partial match (e.g. "python" in "basic python", "react" in "react.js", "html" in "html/css")
        if r in u_clean or u_clean in r:
            return True
        # Common tech & competitive exam aliases
        aliases = {
            "ml": "machine learning",
            "dl": "deep learning",
            "ai": "artificial intelligence",
            "js": "javascript",
            "ts": "typescript",
            "py": "python",
            "postgres": "postgresql",
            "c++": "cpp",
            "k8s": "kubernetes",
            "polity": "indian polity",
            "gk": "general awareness",
            "gs": "general studies",
            "quant": "quantitative aptitude",
            "aptitude": "quantitative aptitude",
            "reasoning": "reasoning ability",
            "teaching": "child pedagogy",
            "accounts": "financial accounting",
            "tax": "direct & indirect tax",
            "audit": "auditing"
        }
        if aliases.get(u_clean) == r or aliases.get(r) == u_clean:
            return True
    return False

def calculate_intelligent_recommendations(logic, creativity, communication, user_skills, preferences):
    """
    Computes weighted multi-vector career recommendation scores.
    Uses neutral baseline (5) only when a trait was left unspecified by the user.
    """
    results = []
    logic_val = 5 if logic is None else logic
    creat_val = 5 if creativity is None else creativity
    comm_val = 5 if communication is None else communication
    preferences = preferences or {}
    
    # Clean user skills
    user_skills_clean = [s.strip().lower() for s in user_skills.split(",")] if user_skills else []
    
    for name, data in career_engine.CAREERS_DB.items():
        # 1. Traits Alignment (25% weight - 25 points max)
        diff_logic = abs(logic_val - data["ideal_traits"]["logic"])
        diff_creat = abs(creat_val - data["ideal_traits"]["creativity"])
        diff_comm = abs(comm_val - data["ideal_traits"]["communication"])
        
        total_diff = diff_logic + diff_creat + diff_comm
        traits_score = 25 * (1 - (total_diff / 27.0))
        
        # 2. Hard Skills Alignment (25% weight - 25 points max)
        required_skills = data["required_skills"]
        match_count = sum(1 for skill in required_skills if is_skill_matched(skill, user_skills_clean))
                
        skills_score = 0
        if required_skills:
            skills_score = 25 * (match_count / len(required_skills))
            
        # 3. Preference Compatibility (25% weight - 25 points max)
        pref_score = 0
        
        # Work Style (5 points)
        pref_work = preferences.get("work_style", "Hybrid")
        if pref_work == "Hybrid" or data["work_style"] == "Hybrid":
            pref_score += 5
        elif pref_work == data["work_style"]:
            pref_score += 5
        else:
            pref_score += 2.5
            
        # Subject Alignment (10 points)
        user_fav_subjects = preferences.get("fav_subjects", [])
        subject_overlap = set(user_fav_subjects).intersection(set(data["fav_subjects"]))
        if subject_overlap:
            pref_score += 10
        else:
            pref_score += 3
            
        # Programming Experience (5 points)
        prog_exp = preferences.get("programming_exp", "Beginner")
        is_coding_role = "Coding" in data["fav_subjects"]
        if is_coding_role:
            if prog_exp == "Expert":
                pref_score += 5
            elif prog_exp == "Intermediate":
                pref_score += 4
            elif prog_exp == "Beginner":
                pref_score += 2.5
            else: # None
                pref_score += 1
        else:
            pref_score += 5 # Full points for non-coding heavy roles
            
        # Math Alignment (5 points)
        user_math = preferences.get("interest_math", False)
        if user_math == data["prefers_math"]:
            pref_score += 5
        else:
            pref_score += 2
            
        # 4. Soft Work Preferences (25% weight - 25 points max)
        soft_score = 0
        
        # Public speaking (8 points)
        user_speaking = preferences.get("public_speaking", False)
        if user_speaking == data["prefers_speaking"]:
            soft_score += 8
        else:
            soft_score += 3
            
        # Team work (8 points)
        user_team = preferences.get("team_work", False)
        if user_team == data["prefers_teamwork"]:
            soft_score += 8
        else:
            soft_score += 3
            
        # Leadership (9 points)
        # Roles like Product Manager and Business Analyst benefit from leadership interest
        user_leadership = preferences.get("leadership_interest", False)
        is_leadership_role = name in ["Product Manager", "Business Analyst"]
        if is_leadership_role:
            if user_leadership:
                soft_score += 9
            else:
                soft_score += 3
        else:
            soft_score += 9
            
        # Total Alignment Percentage
        final_pct = traits_score + skills_score + pref_score + soft_score
        final_pct = max(30.0, min(100.0, final_pct))
        
        # Skill Gap Lists
        already_have = [s for s in required_skills if is_skill_matched(s, user_skills_clean)]
        need_to_learn = [s for s in required_skills if not is_skill_matched(s, user_skills_clean)]
        
        # completion %
        completion_pct = 0
        if required_skills:
            completion_pct = round((len(already_have) / len(required_skills)) * 100, 1)
            
        results.append({
            "career_name": name,
            "match_percentage": round(final_pct, 1),
            "completion_percentage": completion_pct,
            "skills_gap": {
                "already_have": already_have,
                "need_to_learn": need_to_learn
            },
            "salary": data["salary"],
            "demand": data["demand"],
            "growth": data["growth"],
            "difficulty": data["difficulty"],
            "work_style": data["work_style"]
        })
        
    results.sort(key=lambda x: x["match_percentage"], reverse=True)
    return results


def resolve_target_career(matches, pinned_career=None, allow_fallback=True):
    """
    Resolves the active target career match dict from matches.
    If pinned_career matches an entry in matches, returns (match_dict, True).
    If allow_fallback is False and nothing is pinned, returns (None, False) so no career is assumed.
    """
    if not matches:
        return None, False
    if pinned_career:
        for m in matches:
            if m["career_name"] == pinned_career:
                return m, True
    if allow_fallback:
        return matches[0], False
    return None, False


def explain_career_match(career_name, logic, creativity, communication, user_skills, preferences, match_entry):
    """
    Produces transparent, career-specific reasons grounded in the exact scoring factors
    used by calculate_intelligent_recommendations.
    """
    data = career_engine.CAREERS_DB.get(career_name)
    if not data:
        return []
    preferences = preferences or {}
    reasons = []

    skills_gap = match_entry.get("skills_gap", {})
    have = skills_gap.get("already_have", [])
    need = skills_gap.get("need_to_learn", [])
    total_req = len(data.get("required_skills", []))
    if have:
        preview = ", ".join(have[:4]) + ("..." if len(have) > 4 else "")
        msg = f"Matched {len(have)}/{total_req} required skills ({preview})."
        if need:
            next_preview = ", ".join(need[:3]) + (f" (+{len(need) - 3} more)" if len(need) > 3 else "")
            msg += f" Next to learn: {next_preview}."
        reasons.append(msg)
    elif need:
        next_preview = ", ".join(need[:3]) + (f" (+{len(need) - 3} more)" if len(need) > 3 else "")
        reasons.append(f"0/{total_req} required skills matched yet — key {career_name} skills to build: {next_preview}.")

    ideal = data.get("ideal_traits", {})
    if logic is not None and creativity is not None and communication is not None and ideal:
        trait_pairs = [
            ("Logic", logic, ideal.get("logic", 5)),
            ("Creativity", creativity, ideal.get("creativity", 5)),
            ("Communication", communication, ideal.get("communication", 5)),
        ]
        close_parts = [f"{lbl} ({u}/10 vs target {t}/10)" for lbl, u, t in trait_pairs if abs(u - t) <= 2]
        gap_parts = [f"{lbl} ({u}/10 vs target {t}/10)" for lbl, u, t in trait_pairs if abs(u - t) > 2]
        if close_parts:
            reasons.append(f"Trait fit: {', '.join(close_parts)}.")
        elif gap_parts:
            top_trait = max(trait_pairs, key=lambda x: x[2])
            reasons.append(f"Growth area: {career_name} emphasizes {top_trait[0]} ({top_trait[2]}/10; yours: {top_trait[1]}/10).")

    user_subjects = set(preferences.get("fav_subjects", []))
    role_subjects = data.get("fav_subjects", [])
    overlap = user_subjects.intersection(set(role_subjects))
    if overlap:
        reasons.append(f"Matches your focus in {', '.join(sorted(overlap))}.")
    elif role_subjects:
        reasons.append(f"Role focus centers on {', '.join(role_subjects)}.")

    prog_exp = preferences.get("programming_exp")
    is_coding_role = "Coding" in role_subjects
    if prog_exp:
        if is_coding_role:
            if prog_exp in ("Expert", "Intermediate"):
                reasons.append(f"Coding-oriented track fits your {prog_exp} programming experience.")
            else:
                reasons.append(f"Coding-oriented track — you'll strengthen programming from your {prog_exp} level.")
        elif prog_exp in ("None", "Beginner"):
            reasons.append(f"Less coding-heavy than engineering roles — accessible with {prog_exp} programming experience.")

    pref_work = preferences.get("work_style", "")
    role_work = data.get("work_style", "")
    if pref_work and pref_work != "Not Specified":
        if pref_work == role_work or pref_work == "Hybrid" or role_work == "Hybrid":
            reasons.append(f"Compatible with your {pref_work} preference (role style: {role_work}).")

    soft_fits = []
    if preferences.get("interest_math") and data.get("prefers_math"):
        soft_fits.append("quantitative problem-solving")
    if preferences.get("public_speaking") and data.get("prefers_speaking"):
        soft_fits.append("presentation & speaking")
    if preferences.get("team_work") and data.get("prefers_teamwork"):
        soft_fits.append("team collaboration")
    if preferences.get("leadership_interest") and career_name in ("Product Manager", "Business Analyst"):
        soft_fits.append("leadership & coordination")
    if soft_fits:
        reasons.append(f"Aligns with your preference for {', '.join(soft_fits)}.")

    return reasons


def calculate_career_readiness(
    target_match,
    has_calibrated_profile,
    is_pinned,
    roadmap_summary=None,
    latest_ats_score=None,
    latest_interview_score=None,
):
    """
    Computes a transparent Career Readiness Index (0-100) and a 5-stage Career Journey Tracker
    strictly from persisted user data. Unavailable or incomplete components earn 0 points.

    Weights (100 points total):
      - Profile & Role Alignment: 25 pts (0 if profile has not been calibrated)
      - Skill Coverage:           25 pts (acquired required skills / total required skills)
      - Roadmap Execution:        25 pts (completed roadmap tasks / total tasks; 0 if no roadmap)
      - Readiness Evaluation:     25 pts (12.5 pts ATS Resume Score + 12.5 pts Mock Interview Score)
    """
    # 1. Profile & Role Alignment (0 - 25 pts)
    match_pct = float(target_match.get("match_percentage", 0.0)) if target_match else 0.0
    role_fit_pts = round((match_pct / 100.0) * 25.0, 1) if has_calibrated_profile and target_match else 0.0

    # 2. Skill Coverage (0 - 25 pts)
    gap = target_match.get("skills_gap", {}) if target_match else {}
    have_cnt = len(gap.get("already_have", []))
    need_cnt = len(gap.get("need_to_learn", []))
    total_skills = have_cnt + need_cnt
    skill_pct = round((have_cnt / total_skills) * 100.0, 1) if total_skills > 0 else 0.0
    skill_pts = round((have_cnt / total_skills) * 25.0, 1) if total_skills > 0 else 0.0

    # 3. Roadmap Execution (0 - 25 pts)
    if roadmap_summary and roadmap_summary.get("total_tasks", 0) > 0:
        rm_total = roadmap_summary["total_tasks"]
        rm_done = roadmap_summary["completed_tasks"]
        roadmap_pct = roadmap_summary["progress_pct"]
        roadmap_pts = round((rm_done / rm_total) * 25.0, 1)
        has_roadmap = True
    else:
        rm_total = 0
        rm_done = 0
        roadmap_pct = 0.0
        roadmap_pts = 0.0
        has_roadmap = False

    # 4. Readiness Verification: ATS (0 - 12.5) + Mock Interview (0 - 12.5)
    ats_available = latest_ats_score is not None
    interview_available = latest_interview_score is not None
    ats_pts = round((max(0.0, min(100.0, float(latest_ats_score))) / 100.0) * 12.5, 1) if ats_available else 0.0
    interview_pts = round((max(0.0, min(100.0, float(latest_interview_score))) / 100.0) * 12.5, 1) if interview_available else 0.0
    eval_pts = round(ats_pts + interview_pts, 1)

    total_score = round(role_fit_pts + skill_pts + roadmap_pts + eval_pts, 1)

    # 5-Stage Career Journey Tracker
    stage1_status = "completed" if (has_calibrated_profile and is_pinned) else ("in_progress" if (has_calibrated_profile or is_pinned) else "not_started")
    stage2_status = "completed" if (total_skills > 0 and have_cnt == total_skills) else ("in_progress" if have_cnt > 0 else "not_started")
    stage3_status = "completed" if (has_roadmap and rm_done == rm_total) else ("in_progress" if has_roadmap else "not_started")

    if ats_available and interview_available:
        stage4_status = "completed"
    elif ats_available or interview_available:
        stage4_status = "in_progress"
    else:
        stage4_status = "not_started"

    if stage1_status == "completed" and stage3_status == "completed" and stage4_status == "completed":
        stage5_status = "completed"
    elif total_score >= 40.0 or stage4_status != "not_started":
        stage5_status = "in_progress"
    else:
        stage5_status = "not_started"

    target_label = target_match["career_name"] if target_match else "None selected"
    stages = [
        {
            "number": 1,
            "title": "Assessment & Target",
            "page": "🎯 Assessment",
            "status": stage1_status,
            "detail": f"Target: {target_label}" if is_pinned else ("Assessment done — confirm target" if has_calibrated_profile else "Complete profile & assessment"),
        },
        {
            "number": 2,
            "title": "Skill Gap Audit",
            "page": "🧠 Skill Gap",
            "status": stage2_status,
            "detail": f"{have_cnt}/{total_skills} skills ({int(round(skill_pct))}%)" if target_match else "Select a target career first",
        },
        {
            "number": 3,
            "title": "Learning Roadmap",
            "page": "📚 Roadmap",
            "status": stage3_status,
            "detail": f"{rm_done}/{rm_total} tasks ({int(round(roadmap_pct))}%)" if has_roadmap else "Not generated yet",
        },
        {
            "number": 4,
            "title": "Readiness Evaluation",
            "page": "📄 Resume Analyzer" if not ats_available else "🎤 Mock Interview",
            "status": stage4_status,
            "detail": (
                f"ATS: {int(round(latest_ats_score))}/100" if ats_available else "ATS: Not audited"
            ) + " • " + (
                f"Interview: {round(float(latest_interview_score), 1)}/100" if interview_available else "Interview: Not tested"
            ),
        },
        {
            "number": 5,
            "title": "Action & Dossier",
            "page": "💼 Jobs & Internships",
            "status": stage5_status,
            "detail": f"Readiness {total_score}/100",
        },
    ]

    # Next recommended step
    next_step = stages[-1]
    for s in stages[:-1]:
        if s["status"] != "completed":
            next_step = s
            break

    return {
        "readiness_score": total_score,
        "breakdown": {
            "role_fit": {"points": role_fit_pts, "max": 25.0, "available": has_calibrated_profile, "label": f"{match_pct}% match" if has_calibrated_profile else "Assessment pending"},
            "skill_coverage": {"points": skill_pts, "max": 25.0, "available": have_cnt > 0, "label": f"{have_cnt}/{total_skills} skills"},
            "roadmap_execution": {"points": roadmap_pts, "max": 25.0, "available": has_roadmap, "label": f"{rm_done}/{rm_total} tasks" if has_roadmap else "No roadmap"},
            "ats_resume": {"points": ats_pts, "max": 12.5, "available": ats_available, "label": f"{int(round(latest_ats_score))}/100" if ats_available else "Not audited"},
            "mock_interview": {"points": interview_pts, "max": 12.5, "available": interview_available, "label": f"{round(float(latest_interview_score), 1)}/100" if interview_available else "Not completed"},
        },
        "stages": stages,
        "next_step": next_step,
    }
