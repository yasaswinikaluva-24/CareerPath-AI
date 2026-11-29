import streamlit as st
import os
import time
import json
import re
import urllib.parse
import config
import auth
import database
import recommendation
import roadmap
import resume_analyzer
import interview
import report_generator
import dashboard
import utils
import styles
import ai_chat
import govt_exams

import base64

parent_dir = os.path.dirname(os.path.abspath(__file__))
logo_file_path = os.path.join(parent_dir, "assets", "logo_dark.png")

def get_logo_base64():
    if os.path.exists(logo_file_path):
        with open(logo_file_path, "rb") as f:
            return base64.b64encode(f.read()).decode("utf-8")
    return ""

logo_b64 = get_logo_base64()

# Initialize DB tables
database.init_db()

# Page configs
st.set_page_config(
    page_title="CareerPath AI - Personal AI Career Companion",
    page_icon=logo_file_path if os.path.exists(logo_file_path) else "✨",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Inject modern glassmorphic theme styling rules (Purple + Emerald Green theme)
st.markdown(styles.MODERN_CSS, unsafe_allow_html=True)

# Declare Voice Input Custom Component
import streamlit.components.v1 as components
voice_input_component = components.declare_component("voice_input", path=os.path.join(parent_dir, "voice_component"))

# Initialize Session states
if "username" not in st.session_state:
    st.session_state.username = None
if "name" not in st.session_state:
    st.session_state.name = None

# Check if authenticated
if st.session_state.username is None:
    auth.show_auth_page()
    st.stop()

# User is authenticated — enforce strict per-account session isolation
username = st.session_state.username
if st.session_state.get("_active_user") != username:
    saved_nav = st.session_state.get("nav_page") if st.session_state.get("_active_user") is None else None
    saved_name = st.session_state.get("name")
    auth.clear_user_session()
    st.session_state.username = username
    st.session_state.name = saved_name
    st.session_state._active_user = username
    if saved_nav:
        st.session_state.nav_page = saved_nav

if "mock_interview" not in st.session_state:
    st.session_state.mock_interview = {
        "active": False,
        "career_name": "",
        "persona": "Standard Recruiter",
        "history": [],
        "current_question": "",
        "question_count": 0,
        "evaluation": ""
    }

user_profile = database.get_user_profile(username)
if not user_profile:
    auth.clear_user_session()
    st.rerun()

if not st.session_state.get("name"):
    st.session_state.name = user_profile.get("name") or username

is_pro = database.get_user_subscription(username)
st.session_state.is_pro = is_pro

# Load actual user-entered values ONLY (no fabricated skills, traits, or career)
logic = user_profile.get("logic")
creativity = user_profile.get("creativity")
communication = user_profile.get("communication")
raw_skills = user_profile.get("skills")
user_skills = raw_skills.strip() if (raw_skills and raw_skills.strip()) else ""
preferences = user_profile.get("preferences", {})
education_level = user_profile.get("education_level", "")
career_goals = user_profile.get("career_goals", "")
weekly_hours = user_profile.get("weekly_hours")
learning_style = user_profile.get("learning_style", "")
journey_started = user_profile.get("journey_started", False)

active_assessment = database.get_latest_assessment(username)
completed_assessment = database.get_latest_assessment(username, status="completed")

has_calibrated_profile = bool(completed_assessment) or bool(user_skills) or bool(
    preferences.get("assessment_completed")
) or bool(preferences.get("work_style") and preferences.get("work_style") != "Not Specified") or bool(
    preferences.get("fav_subjects")
)

pinned_career = preferences.get("target_career", "").strip() if isinstance(preferences.get("target_career"), str) else ""

# Only compute career matches when user has provided assessment/profile input or pinned a target
matches = (
    recommendation.calculate_intelligent_recommendations(logic, creativity, communication, user_skills, preferences)
    if (has_calibrated_profile or pinned_career)
    else []
)
top_match, is_pinned = recommendation.resolve_target_career(matches, pinned_career, allow_fallback=False)
target_career_name = top_match["career_name"] if top_match else None

# Load persisted target-career roadmap, ATS audit, and mock interview data strictly for this user
latest_career_res = database.get_latest_career_result(username, target_career_name) if target_career_name else None
active_roadmap_id = latest_career_res.get("roadmap_id") if latest_career_res else None
saved_roadmap = latest_career_res["roadmap"] if (latest_career_res and latest_career_res.get("roadmap")) else None
saved_rm_progress = latest_career_res["roadmap_progress"] if latest_career_res else []
roadmap_summary = roadmap.get_roadmap_summary(saved_roadmap, saved_rm_progress) if saved_roadmap else None

latest_ats_audit = database.get_latest_resume_audit(username, target_career=target_career_name) if target_career_name else None
latest_ats_score = latest_ats_audit["score"] if (latest_ats_audit and latest_ats_audit.get("score") is not None) else None

int_history_target = database.get_mock_interview_history(username, career_name=target_career_name) if target_career_name else []
latest_interview_score = (
    int_history_target[0]["score"]
    if (int_history_target and int_history_target[0].get("score") is not None)
    else None
)

readiness_data = recommendation.calculate_career_readiness(
    top_match,
    has_calibrated_profile=has_calibrated_profile,
    is_pinned=is_pinned,
    roadmap_summary=roadmap_summary,
    latest_ats_score=latest_ats_score,
    latest_interview_score=latest_interview_score,
)

# Helper function to speak AI text inside application
def speak_ai(text):
    if text:
        clean_text = text.replace("'", "\\'").replace("\n", " ").replace('"', '\\"')
        tts_script = f"""
        <script>
        if ('speechSynthesis' in window) {{
            window.speechSynthesis.cancel();
            var msg = new SpeechSynthesisUtterance("{clean_text}");
            msg.rate = 1.0;
            window.speechSynthesis.speak(msg);
        }}
        </script>
        """
        st.components.v1.html(tts_script, height=0, width=0)

# Subscription Modal Dialog (1 Month, 1 Year, 3 Years)
@st.dialog("🚀 Upgrade to CareerPath Pro", width="large")
def show_subscription_modal():
    st.markdown("""
<div style='text-align: center; margin-bottom: 20px;'>
<h2 style='color: #F8FAFC; margin: 0; font-size: 1.6rem;'>Choose Your Career Acceleration Plan</h2>
<p style='color: #94A3B8; font-size: 0.95rem; margin-top: 6px;'>Select a subscription tenure to unlock unlimited AI consultations, mock interviews, and career roadmaps.</p>
</div>

<!-- 3 Subscription Cards Grid -->
<div style='display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; margin-bottom: 20px;'>
<div style='background: rgba(255, 255, 255, 0.03); border: 1px solid rgba(255, 255, 255, 0.1); border-radius: 14px; padding: 18px; text-align: center;'>
<div style='background: rgba(255, 255, 255, 0.08); color: #94A3B8; font-size: 0.72rem; font-weight: 700; padding: 3px 10px; border-radius: 10px; display: inline-block; margin-bottom: 8px;'>FLEXIBLE</div>
<div style='color: #F8FAFC; font-weight: 700; font-size: 1.1rem;'>1 Month</div>
<div style='font-size: 1.8rem; font-weight: 800; color: #F8FAFC; margin: 6px 0;'>₹499</div>
<div style='color: #94A3B8; font-size: 0.8rem;'>₹499 / month</div>
<hr style='border-color: rgba(255, 255, 255, 0.08); margin: 12px 0;'>
<div style='font-size: 0.8rem; color: #CBD5E1; text-align: left; line-height: 1.6;'>
✔ Unlimited AI Career Chat<br>
✔ AI Mock Interviews<br>
✔ Full ATS Resume Audits
</div>
</div>

<div style='background: rgba(139, 92, 246, 0.08); border: 2px solid #8B5CF6; border-radius: 14px; padding: 18px; text-align: center; box-shadow: 0 4px 20px rgba(139, 92, 246, 0.25);'>
<div style='background: linear-gradient(135deg, #8B5CF6, #10B981); color: white; font-size: 0.72rem; font-weight: 700; padding: 3px 10px; border-radius: 10px; display: inline-block; margin-bottom: 8px;'>🔥 MOST POPULAR</div>
<div style='color: #F8FAFC; font-weight: 700; font-size: 1.1rem;'>1 Year</div>
<div style='font-size: 1.8rem; font-weight: 800; color: #A78BFA; margin: 6px 0;'>₹3,999</div>
<div style='color: #34D399; font-size: 0.8rem; font-weight: 600;'>₹333 / month (Save 33%)</div>
<hr style='border-color: rgba(139, 92, 246, 0.25); margin: 12px 0;'>
<div style='font-size: 0.8rem; color: #CBD5E1; text-align: left; line-height: 1.6;'>
✔ Everything in 1 Month<br>
✔ 24-Week Interactive Roadmap<br>
✔ Priority Internship Apply<br>
✔ Career Dossier PDF Export
</div>
</div>

<div style='background: rgba(16, 185, 129, 0.06); border: 1px solid rgba(16, 185, 129, 0.4); border-radius: 14px; padding: 18px; text-align: center;'>
<div style='background: rgba(16, 185, 129, 0.2); color: #34D399; font-size: 0.72rem; font-weight: 700; padding: 3px 10px; border-radius: 10px; display: inline-block; margin-bottom: 8px;'>👑 BEST VALUE</div>
<div style='color: #F8FAFC; font-weight: 700; font-size: 1.1rem;'>3 Years</div>
<div style='font-size: 1.8rem; font-weight: 800; color: #34D399; margin: 6px 0;'>₹7,999</div>
<div style='color: #34D399; font-size: 0.8rem; font-weight: 600;'>₹222 / month (Save 55%)</div>
<hr style='border-color: rgba(16, 185, 129, 0.2); margin: 12px 0;'>
<div style='font-size: 0.8rem; color: #CBD5E1; text-align: left; line-height: 1.6;'>
✔ College-to-Career Pass<br>
✔ Unlimited AI Career Mentorship<br>
✔ Lifetime Access to Career Tools<br>
✔ All Future Feature Upgrades
</div>
</div>
</div>
""", unsafe_allow_html=True)
    
    plan_key = st.radio(
        "Select Your Subscription Tenure:",
        [
            "⚡ 1 Month Plan — ₹499",
            "🔥 1 Year Plan — ₹3,999 (Most Popular • Save 33%)",
            "👑 3 Years Plan — ₹7,999 (Best Value • Save 55%)"
        ],
        index=1,
        horizontal=True
    )
    
    if "1 Month" in plan_key:
        plan_name = "1 Month Pro Pass"
        amount = 499
        tenure_label = "1 Month (30 Days)"
        subtotal = 499
        discount = 0
    elif "1 Year" in plan_key:
        plan_name = "1 Year Pro Membership"
        amount = 3999
        tenure_label = "1 Year (365 Days)"
        subtotal = 5988
        discount = 1989
    else:
        plan_name = "3 Years Pro Ultimate"
        amount = 7999
        tenure_label = "3 Years (1,095 Days)"
        subtotal = 17964
        discount = 9965

    st.markdown("---")
    
    # Order Summary & Payment Details side-by-side
    col_sum, col_pay = st.columns([1, 1.2], gap="large")
    
    with col_sum:
        st.markdown(f"""
<div class='glass-card' style='padding: 18px !important;'>
<div style='font-weight: 700; color: #F8FAFC; font-size: 1rem; margin-bottom: 12px;'>📋 Order Summary</div>
<div style='display: flex; justify-content: space-between; color: #CBD5E1; font-size: 0.88rem; margin-bottom: 8px;'>
<span>Plan:</span>
<span style='font-weight: 600; color: #F8FAFC;'>{plan_name}</span>
</div>
<div style='display: flex; justify-content: space-between; color: #CBD5E1; font-size: 0.88rem; margin-bottom: 8px;'>
<span>Duration:</span>
<span>{tenure_label}</span>
</div>
<div style='display: flex; justify-content: space-between; color: #CBD5E1; font-size: 0.88rem; margin-bottom: 8px;'>
<span>Subtotal:</span>
<span>₹{subtotal:,}</span>
</div>
<div style='display: flex; justify-content: space-between; color: #34D399; font-size: 0.88rem; margin-bottom: 8px;'>
<span>Special Discount:</span>
<span>-₹{discount:,}</span>
</div>
<hr style='border-color: rgba(255, 255, 255, 0.08); margin: 10px 0;'>
<div style='display: flex; justify-content: space-between; color: #F8FAFC; font-weight: 800; font-size: 1.15rem;'>
<span>Total Payable:</span>
<span style='color: #34D399;'>₹{amount:,}</span>
</div>
<div style='font-size: 0.75rem; color: #94A3B8; margin-top: 6px;'>* Inclusive of 18% GST & all taxes</div>
</div>
<div style='margin-top: 12px; font-size: 0.75rem; color: #94A3B8; display: flex; align-items: center; gap: 6px;'>
🔒 <span>256-Bit SSL Encrypted &bull; RBI-Compliant Gateway UI</span>
</div>
""", unsafe_allow_html=True)

    with col_pay:
        st.markdown("<div style='font-weight: 700; color: #F8FAFC; font-size: 1rem; margin-bottom: 10px;'>💳 Payment Method (INR)</div>", unsafe_allow_html=True)
        pay_method = st.radio(
            "Select Payment Method:",
            ["⚡ UPI / QR Code", "💳 Credit / Debit Card", "🏦 Net Banking"],
            horizontal=True,
            label_visibility="collapsed"
        )
        
        if "UPI" in pay_method:
            upi_opt = st.radio("UPI Mode:", ["Enter UPI ID", "Show Scan & Pay QR"], horizontal=True)
            if upi_opt == "Enter UPI ID":
                st.text_input("Enter UPI ID / VPA:", placeholder="yourname@okhdfcbank or 9876543210@paytm")
                st.caption("Supports Google Pay, PhonePe, Paytm, BHIM & all bank UPI apps.")
            else:
                st.markdown(f"""
<div style='background: rgba(255, 255, 255, 0.04); border: 1px dashed rgba(255, 255, 255, 0.25); border-radius: 12px; padding: 14px; text-align: center; margin: 8px 0;'>
<div style='font-size: 2.2rem; margin-bottom: 4px;'>📱</div>
<div style='font-weight: 700; color: #F8FAFC; font-size: 0.92rem;'>Scan to Pay ₹{amount:,}</div>
<div style='font-size: 0.78rem; color: #94A3B8; margin-top: 4px;'>Open GPay, PhonePe, Paytm, or BHIM</div>
<div style='background: white; color: black; display: inline-block; padding: 6px 14px; border-radius: 6px; font-weight: 700; font-size: 0.8rem; margin-top: 8px; letter-spacing: 0.5px;'>
UPI ID: careerpath.pro@icici
</div>
</div>
""", unsafe_allow_html=True)
        elif "Card" in pay_method:
            st.text_input("Cardholder Name:", placeholder="Name on Card")
            st.text_input("Card Number:", placeholder="4123 4567 8901 2345", max_chars=19)
            col_c1, col_c2 = st.columns(2)
            with col_c1:
                st.text_input("Expiry (MM/YY):", placeholder="MM/YY", max_chars=5)
            with col_c2:
                st.text_input("CVV:", placeholder="•••", max_chars=4, type="password")
            st.caption("Accepted: RuPay, Visa, Mastercard, Maestro.")
        else:
            st.selectbox("Select Your Bank:", [
                "State Bank of India (SBI)",
                "HDFC Bank",
                "ICICI Bank",
                "Axis Bank",
                "Kotak Mahindra Bank",
                "Punjab National Bank",
                "Bank of Baroda",
                "Other Netbanking Banks"
            ])
            st.caption("You will be securely redirected to the bank's authentication portal.")
            
        st.write("")
        if st.button(f"💳 Pay ₹{amount:,} & Activate Pro", use_container_width=True, type="primary"):
            with st.spinner(f"Connecting to Secure Gateway for ₹{amount:,}... Please do not close or refresh."):
                time.sleep(1.2)
                database.upgrade_to_pro(username)
                st.session_state.is_pro = True
                st.success(f"🎉 Payment of ₹{amount:,} Successful! Your {plan_name} is now active!")
                st.balloons()
                st.rerun()

member_badge_html = "<div style='font-size: 0.75rem; color: #34D399; font-weight: 600;'>⚡ Pro Member</div>" if is_pro else "<div style='font-size: 0.75rem; color: #94A3B8; font-weight: 600;'>🌱 Free Member</div>"

# =========================================================
# TOP NAVIGATION / HEADER BAR (WITH REAL SEARCH & NOTIFICATIONS)
# =========================================================
top_card = st.container()
with top_card:
    h_col1, h_col2, h_col3, h_col4 = st.columns([2.6, 2.0, 0.45, 1.4], vertical_alignment="center")
    
    with h_col1:
        logo_header_html = f"<img src='data:image/png;base64,{logo_b64}' style='width: 48px; height: 48px; border-radius: 12px; object-fit: cover; box-shadow: 0 4px 18px rgba(139, 92, 246, 0.45); border: 1px solid rgba(139, 92, 246, 0.3);'>" if logo_b64 else "<div style='background: linear-gradient(135deg, #7C3AED, #10B981); width: 44px; height: 44px; border-radius: 12px; display: flex; align-items: center; justify-content: center; box-shadow: 0 4px 15px rgba(139, 92, 246, 0.4); font-size: 20px;'>✨</div>"
        st.markdown(f"""
<div style='display: flex; align-items: center; gap: 14px;'>
    {logo_header_html}
    <div>
        <h2 class='gradient-title' style='font-size: 1.9rem; text-align: left; margin: 0; line-height: 1.15;'>CareerPath AI</h2>
        <p style='margin: 0; font-size: 0.82rem; color: #94A3B8; font-weight: 400;'>Your AI-powered personal career companion</p>
    </div>
</div>
""", unsafe_allow_html=True)

    with h_col2:
        search_query = st.text_input(
            "Search",
            placeholder="🔍 Search careers, skills, or tools...",
            label_visibility="collapsed",
            key="header_search_input"
        )

    with h_col3:
        with st.popover("🔔", use_container_width=True):
            st.markdown("<h4 style='margin:0 0 10px 0; color:#F8FAFC;'>🔔 Notifications</h4>", unsafe_allow_html=True)
            st.markdown("""
<div style='display: flex; flex-direction: column; gap: 10px;'>
    <div style='background: rgba(255, 255, 255, 0.03); border: 1px solid rgba(255, 255, 255, 0.08); border-radius: 8px; padding: 10px;'>
        <div style='font-size: 0.85rem; font-weight: 700; color: #34D399;'>✨ New Feature Live!</div>
        <div style='font-size: 0.78rem; color: #CBD5E1; margin-top: 2px;'>Govt & Competitive Exams Hub added: UPSC, SSC CGL & Bank PO now supported!</div>
    </div>
    <div style='background: rgba(255, 255, 255, 0.03); border: 1px solid rgba(255, 255, 255, 0.08); border-radius: 8px; padding: 10px;'>
        <div style='font-size: 0.85rem; font-weight: 700; color: #A78BFA;'>🎯 Skill Gap Updated</div>
        <div style='font-size: 0.78rem; color: #CBD5E1; margin-top: 2px;'>You can now mark skills as acquired directly from the Skill Gap page.</div>
    </div>
    <div style='background: rgba(255, 255, 255, 0.03); border: 1px solid rgba(255, 255, 255, 0.08); border-radius: 8px; padding: 10px;'>
        <div style='font-size: 0.85rem; font-weight: 700; color: #F59E0B;'>⚡ Pro Membership</div>
        <div style='font-size: 0.78rem; color: #CBD5E1; margin-top: 2px;'>Unlock 24-week custom roadmaps, voice mock interviews & priority internship access.</div>
    </div>
</div>
""", unsafe_allow_html=True)
            st.write("")
            if st.button("Mark All as Read", use_container_width=True):
                st.toast("✅ All notifications marked as read!")

    with h_col4:
        st.markdown(f"""
<div style='display: flex; align-items: center; gap: 10px; justify-content: flex-end;'>
    <div style='width: 38px; height: 38px; border-radius: 50%; background: linear-gradient(135deg, #8B5CF6, #10B981); display: flex; align-items: center; justify-content: center; font-weight: 700; color: white;'>
        {st.session_state.name[0] if st.session_state.name else 'Y'}
    </div>
    <div>
        <div style='font-weight: 600; color: #F8FAFC; font-size: 0.88rem;'>{st.session_state.name}</div>
        {member_badge_html}
    </div>
</div>
""", unsafe_allow_html=True)

# Instant Search Results Palette if user entered query
if search_query and search_query.strip():
    q = search_query.strip().lower()
    matching_careers = [c for c in recommendation.career_engine.CAREERS_DB.keys() if q in c.lower() or any(q in s.lower() for s in recommendation.career_engine.CAREERS_DB[c]["required_skills"])]
    page_shortcuts = {
        "AI Career Chat": ("💬 AI Career Chat", "Ask questions and get AI career guidance"),
        "Assessment": ("🎯 Assessment", "Calibrate your traits, preferences, and skills"),
        "Skill Gap": ("🧠 Skill Gap", "Analyze acquired skills vs skills to learn"),
        "Roadmap": ("📚 Roadmap", "Interactive 30/60/90-day learning roadmap"),
        "Resume Analyzer": ("📄 Resume Analyzer", "Upload your resume for instant ATS audit"),
        "Mock Interview": ("🎤 Mock Interview", "Interactive AI voice interview with scoring"),
        "Career Comparison": ("⚖️ Career Comparison", "Compare two careers head-to-head"),
        "Govt & Competitive Exams": ("🏛️ Govt & Competitive Exams", "UPSC, SSC CGL, Banking & Teaching hub"),
        "Jobs & Internships": ("💼 Jobs & Internships", "Explore curated live internships and jobs"),
        "Profile & Settings": ("👤 Profile & Settings", "Manage profile, XP, and subscriptions")
    }
    matching_pages = [(k, v[0], v[1]) for k, v in page_shortcuts.items() if q in k.lower() or q in v[1].lower()]

    with st.expander(f"🔍 Search Results for '{search_query}' ({len(matching_careers) + len(matching_pages)} found)", expanded=True):
        if not matching_careers and not matching_pages:
            st.info(f"No results found for '{search_query}'. Try searching for 'Python', 'UPSC', 'Interview', 'Resume', or 'Roadmap'.")
        else:
            if matching_pages:
                st.markdown("##### 🛠️ Matching Tools & Pages")
                p_cols = st.columns(min(len(matching_pages), 3))
                for idx, (p_name, nav_val, p_desc) in enumerate(matching_pages):
                    with p_cols[idx % 3]:
                        st.markdown(f"<div style='font-weight:600; color:#A78BFA; font-size:0.9rem;'>{p_name}</div><div style='font-size:0.75rem; color:#94A3B8; margin-bottom:6px;'>{p_desc}</div>", unsafe_allow_html=True)
                        def make_nav_cb(nv):
                            def cb():
                                st.session_state.nav_page = nv
                            return cb
                        st.button(f"Go to {p_name} ↗", key=f"search_nav_{p_name}", on_click=make_nav_cb(nav_val))
            if matching_careers:
                st.markdown("##### 🎯 Matching Careers")
                c_cols = st.columns(min(len(matching_careers), 3))
                for idx, c_name in enumerate(matching_careers[:6]):
                    c_data = recommendation.career_engine.CAREERS_DB[c_name]
                    with c_cols[idx % 3]:
                        st.markdown(f"""
<div class='glass-card' style='padding: 10px !important; margin-bottom: 6px;'>
    <div style='font-weight: 700; color: #F8FAFC; font-size: 0.88rem;'>{c_name}</div>
    <div style='font-size: 0.75rem; color: #34D399;'>💰 {c_data['salary']}</div>
</div>
""", unsafe_allow_html=True)
                        def make_career_cb(cn):
                            def cb():
                                st.session_state.nav_page = "📚 Roadmap"
                                st.session_state.target_roadmap_role = cn
                            return cb
                        st.button(f"View {c_name} ↗", key=f"search_c_{c_name}", on_click=make_career_cb(c_name))

st.markdown("<div style='height: 14px;'></div>", unsafe_allow_html=True)


# =========================================================
# SIDEBAR NAVIGATION
# =========================================================
logo_sidebar_html = f"<img src='data:image/png;base64,{logo_b64}' style='width: 78px; height: 78px; border-radius: 18px; margin-bottom: 10px; box-shadow: 0 6px 20px rgba(139, 92, 246, 0.4); border: 1px solid rgba(139, 92, 246, 0.35);'>" if logo_b64 else ""
st.sidebar.markdown(f"""
<div style='text-align: center; padding: 10px 0 16px 0;'>
    {logo_sidebar_html}
    <div style='font-size: 1.3rem; font-weight: 800; color: #F8FAFC; margin-bottom: 2px;'>CareerPath AI</div>
    <span class='badge-have' style='font-size: 0.75rem;'>@{username}</span>
</div>
""", unsafe_allow_html=True)

nav_options = [
    "🏠 Dashboard",
    "💬 AI Career Chat",
    "🎯 Assessment",
    "🧠 Skill Gap",
    "📚 Roadmap",
    "📄 Resume Analyzer",
    "🎤 Mock Interview",
    "⚖️ Career Comparison",
    "🏛️ Govt & Competitive Exams",
    "💼 Jobs & Internships",
    "👤 Profile & Settings"
]

if "nav_page" not in st.session_state or st.session_state.nav_page not in nav_options:
    st.session_state.nav_page = "🏠 Dashboard"

page = st.sidebar.radio(
    "Navigation",
    nav_options,
    key="nav_page",
    label_visibility="collapsed"
)

st.sidebar.divider()

# PRO UPGRADE / STATUS CARD AT SIDEBAR BOTTOM
if is_pro:
    st.sidebar.markdown("""
<div class='glass-card' style='padding: 16px !important; margin-top: 20px; border-color: rgba(16, 185, 129, 0.35) !important; background: rgba(16, 185, 129, 0.05);'>
<div style='display: flex; align-items: center; justify-content: space-between; margin-bottom: 6px;'>
<div style='font-weight: 700; color: #34D399; font-size: 0.95rem;'>⚡ Pro Plan Active</div>
<span style='background: rgba(16, 185, 129, 0.2); color: #34D399; padding: 2px 8px; border-radius: 10px; font-size: 0.7rem; font-weight: 700; border: 1px solid rgba(16, 185, 129, 0.4);'>PRO</span>
</div>
<p style='font-size: 0.8rem; color: #94A3B8; margin: 0; line-height: 1.4;'>All premium AI models, ATS analysis, and internship tools unlocked.</p>
</div>
""", unsafe_allow_html=True)
else:
    st.sidebar.markdown("""
<div class='glass-card' style='padding: 16px !important; margin-top: 20px; border-color: rgba(139, 92, 246, 0.25) !important;'>
<div style='font-weight: 700; color: #F8FAFC; font-size: 0.95rem; margin-bottom: 4px;'>🚀 Upgrade to Pro</div>
<p style='font-size: 0.8rem; color: #94A3B8; margin-bottom: 10px; line-height: 1.3;'>1 Month (₹499) &bull; 1 Year (₹3,999) &bull; 3 Years (₹7,999). Unlock full AI career acceleration.</p>
</div>
""", unsafe_allow_html=True)
    if st.sidebar.button("Upgrade to Pro ✨", use_container_width=True, type="primary"):
        show_subscription_modal()

if st.sidebar.button("🚪 Log Out"):
    auth.clear_user_session()
    st.rerun()

def go_to_page(target_page, roadmap_role=None, assess_tab=None):
    st.session_state.nav_page = target_page
    if roadmap_role:
        st.session_state.target_roadmap_role = roadmap_role
    if assess_tab:
        st.session_state[f"assess_stage_{username}"] = assess_tab


# =========================================================
# PAGE 1: 🏠 DASHBOARD / NEW USER WELCOME
# =========================================================
if page == "🏠 Dashboard":
    if not journey_started:
        st.markdown(f"""
<div class='glass-card' style='border-left: 4px solid #10B981; padding: 26px 28px !important;'>
<div style='font-size: 0.78rem; color: #34D399; font-weight: 700; text-transform: uppercase; letter-spacing: 0.9px;'>Welcome to CareerPath AI</div>
<h1 style='margin: 6px 0 8px 0; color: #F8FAFC; font-size: 2rem; font-weight: 800;'>Hello, {st.session_state.name} 👋</h1>
<p style='color: #CBD5E1; font-size: 0.98rem; line-height: 1.55; max-width: 760px; margin-bottom: 18px;'>
Discover career paths that genuinely fit your strengths, interests, and working style—and turn your chosen goal into an actionable skill-gap and learning plan.
Nothing is assumed or pre-filled: every recommendation and readiness score comes strictly from your own inputs.
</p>
<div style='font-size: 0.78rem; color: #A78BFA; font-weight: 700; text-transform: uppercase; letter-spacing: 0.7px; margin-bottom: 10px;'>Your 3-Stage Starting Journey</div>
<div style='display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; margin-bottom: 16px;'>
<div style='background: rgba(139,92,246,0.08); border: 1px solid rgba(139,92,246,0.28); border-radius: 12px; padding: 14px;'>
<div style='color:#A78BFA; font-weight:700; font-size:0.75rem;'>STAGE 1 &bull; OPTIONAL</div>
<div style='color:#F8FAFC; font-weight:700; font-size:0.95rem; margin:4px 0;'>1. Profile Setup</div>
<div style='color:#94A3B8; font-size:0.8rem; line-height:1.4;'>Share your education, current skills, and goals—or skip straight to the assessment.</div>
</div>
<div style='background: rgba(139,92,246,0.08); border: 1px solid rgba(139,92,246,0.28); border-radius: 12px; padding: 14px;'>
<div style='color:#A78BFA; font-weight:700; font-size:0.75rem;'>STAGE 2 &bull; 3 QUICK STEPS</div>
<div style='color:#F8FAFC; font-weight:700; font-size:0.95rem; margin:4px 0;'>2. Career Assessment</div>
<div style='color:#94A3B8; font-size:0.8rem; line-height:1.4;'>Reflect on your traits, interests, and work style. Save a draft and resume anytime.</div>
</div>
<div style='background: rgba(16,185,129,0.08); border: 1px solid rgba(16,185,129,0.28); border-radius: 12px; padding: 14px;'>
<div style='color:#34D399; font-weight:700; font-size:0.75rem;'>STAGE 3 &bull; YOUR CHOICE</div>
<div style='color:#F8FAFC; font-weight:700; font-size:0.95rem; margin:4px 0;'>3. Career Discovery</div>
<div style='color:#94A3B8; font-size:0.8rem; line-height:1.4;'>Compare transparent career matches and <strong>Confirm &amp; Pin</strong> your target role.</div>
</div>
</div>
<div style='background: rgba(255,255,255,0.03); border: 1px solid rgba(255,255,255,0.08); border-radius: 10px; padding: 10px 14px; font-size: 0.82rem; color: #CBD5E1;'>
<strong style='color:#34D399;'>What unlocks next:</strong> Once you pin a target career, CareerPath AI unlocks your personalized <strong>Skill Gap Audit</strong>, <strong>AI Learning Roadmap</strong>, <strong>Resume &amp; Mock Interview Prep</strong>, and <strong>Career Readiness Index</strong>.
</div>
</div>
""", unsafe_allow_html=True)

        def start_journey_cb():
            database.set_journey_started(username, True)
            st.session_state.nav_page = "🎯 Assessment"
            st.session_state[f"assess_stage_{username}"] = "👤 1. Profile Setup"

        st.button("🚀 Start My Career Journey", key="btn_start_journey", type="primary", use_container_width=True, on_click=start_journey_cb)
        st.caption("Prefer to browse first? Optional tools (AI Career Chat, Career Comparison, Govt Exams, Jobs) are available anytime in the sidebar.")
    else:
        # 5 REAL DYNAMIC TOP STATISTICS CARDS (scoped strictly to user's pinned Target Career)
        if top_match:
            have_cnt = len(top_match['skills_gap'].get('already_have', []))
            total_cnt = have_cnt + len(top_match['skills_gap'].get('need_to_learn', []))
            skills_stat = f"{have_cnt} / {total_cnt}" if total_cnt > 0 else "0 / 0"
            skill_comp_pct = int(round(top_match.get("completion_percentage", (have_cnt / total_cnt * 100) if total_cnt > 0 else 0)))
            skills_sub = f"{skill_comp_pct}% Matched" if total_cnt > 0 else "No skills added"
            match_stat = f"{top_match['match_percentage']}%"
            match_sub = target_career_name
        else:
            have_cnt, total_cnt, skill_comp_pct = 0, 0, 0
            skills_stat = "--"
            skills_sub = "Select a target first"
            match_stat = "--"
            match_sub = "No Target Selected"

        ats_stat = f"{int(round(latest_ats_score))} / 100" if latest_ats_score is not None else "-- / 100"
        ats_sub = "ATS Audited" if latest_ats_score is not None else "Not Audited"

        int_stat = f"{round(float(latest_interview_score), 1)} / 100" if latest_interview_score is not None else "-- / 100"
        int_sub = "Latest Interview" if latest_interview_score is not None else "Not Tested"

        if roadmap_summary:
            rm_sub = f"{roadmap_summary['completed_tasks']}/{roadmap_summary['total_tasks']} Tasks ({int(round(roadmap_summary['progress_pct']))}%)"
        else:
            rm_sub = "No Roadmap Yet"

        c1, c2, c3, c4, c5 = st.columns(5)

        with c1:
            st.markdown(f"""
            <div class='glass-card' style='text-align: center; border-left: 3px solid #8B5CF6;'>
                <div style='font-size: 0.8rem; color: #94A3B8; font-weight: 600;'>Target Career</div>
                <div style='font-size: 1.8rem; font-weight: 800; color: #A78BFA; margin: 4px 0;'>{match_stat}</div>
                <div style='font-size: 0.75rem; color: #34D399; font-weight: 600;'>{match_sub}</div>
            </div>
            """, unsafe_allow_html=True)
        with c2:
            st.markdown(f"""
            <div class='glass-card' style='text-align: center; border-left: 3px solid #10B981;'>
                <div style='font-size: 0.8rem; color: #94A3B8; font-weight: 600;'>Skills Acquired</div>
                <div style='font-size: 1.8rem; font-weight: 800; color: #34D399; margin: 4px 0;'>{skills_stat}</div>
                <div style='font-size: 0.75rem; color: #CBD5E1;'>{skills_sub}</div>
            </div>
            """, unsafe_allow_html=True)
        with c3:
            st.markdown(f"""
            <div class='glass-card' style='text-align: center; border-left: 3px solid #10B981;'>
                <div style='font-size: 0.8rem; color: #94A3B8; font-weight: 600;'>ATS Score</div>
                <div style='font-size: 1.8rem; font-weight: 800; color: #34D399; margin: 4px 0;'>{ats_stat}</div>
                <div style='font-size: 0.75rem; color: #34D399;'>{ats_sub}</div>
            </div>
            """, unsafe_allow_html=True)
        with c4:
            st.markdown(f"""
            <div class='glass-card' style='text-align: center; border-left: 3px solid #8B5CF6;'>
                <div style='font-size: 0.8rem; color: #94A3B8; font-weight: 600;'>Interview Score</div>
                <div style='font-size: 1.8rem; font-weight: 800; color: #A78BFA; margin: 4px 0;'>{int_stat}</div>
                <div style='font-size: 0.75rem; color: #A78BFA;'>{int_sub}</div>
            </div>
            """, unsafe_allow_html=True)
        with c5:
            st.markdown(f"""
            <div class='glass-card' style='text-align: center; border-left: 3px solid #8B5CF6;'>
                <div style='font-size: 0.8rem; color: #94A3B8; font-weight: 600;'>Career Readiness</div>
                <div style='font-size: 1.8rem; font-weight: 800; color: #F8FAFC; margin: 4px 0;'>{readiness_data['readiness_score']} / 100</div>
                <div style='font-size: 0.75rem; color: #34D399;'>{rm_sub}</div>
            </div>
            """, unsafe_allow_html=True)

        # CENTRAL CAREER READINESS & 5-STAGE JOURNEY TRACKER
        with st.container(border=True):
            jr_top_l, jr_top_r = st.columns([2.2, 1.3], vertical_alignment="center")
            with jr_top_l:
                target_heading = target_career_name if is_pinned else "No Target Career Selected Yet"
                st.markdown(f"""
                <div style='display: flex; align-items: baseline; gap: 12px; flex-wrap: wrap;'>
                    <span style='font-size: 0.82rem; color: #A78BFA; font-weight: 700; text-transform: uppercase; letter-spacing: 0.7px;'>📌 Career Journey</span>
                    <span style='font-size: 1.15rem; font-weight: 800; color: #F8FAFC;'>{target_heading}</span>
                    <span style='font-size: 0.9rem; color: #34D399; font-weight: 700;'>Readiness: {readiness_data['readiness_score']} / 100</span>
                </div>
                """, unsafe_allow_html=True)
            with jr_top_r:
                if is_pinned:
                    if st.button("🔄 Change Target Career", key="dash_change_target", use_container_width=True, on_click=go_to_page, args=("🎯 Assessment", None, "🧭 3. Career Discovery")):
                        pass
                else:
                    discovery_tab = "🧭 3. Career Discovery" if has_calibrated_profile else "📝 2. Career Assessment"
                    btn_txt = "📌 Select Target Career" if has_calibrated_profile else "📝 Complete Assessment"
                    st.button(btn_txt, key="dash_pick_target", use_container_width=True, on_click=go_to_page, args=("🎯 Assessment", None, discovery_tab))

            st.progress(min(1.0, max(0.0, readiness_data["readiness_score"] / 100.0)))

            bd = readiness_data["breakdown"]
            st.markdown(f"""
            <div style='display: flex; flex-wrap: wrap; gap: 10px; margin: 6px 0 12px 0; font-size: 0.8rem; color: #CBD5E1;'>
                <span>🧭 Role Fit: <b>{bd['role_fit']['points']}/{int(bd['role_fit']['max'])}</b> ({bd['role_fit']['label']})</span>
                <span>&bull; 🧩 Skills: <b>{bd['skill_coverage']['points']}/{int(bd['skill_coverage']['max'])}</b> ({bd['skill_coverage']['label']})</span>
                <span>&bull; 📚 Roadmap: <b>{bd['roadmap_execution']['points']}/{int(bd['roadmap_execution']['max'])}</b> ({bd['roadmap_execution']['label']})</span>
                <span>&bull; 📄 ATS: <b>{bd['ats_resume']['points']}/{bd['ats_resume']['max']}</b> ({bd['ats_resume']['label']})</span>
                <span>&bull; 🎤 Interview: <b>{bd['mock_interview']['points']}/{bd['mock_interview']['max']}</b> ({bd['mock_interview']['label']})</span>
            </div>
            """, unsafe_allow_html=True)

            stage_cols = st.columns(5)
            for idx, stg in enumerate(readiness_data["stages"]):
                if stg["status"] == "completed":
                    s_color, s_bg, s_border, s_icon = "#34D399", "rgba(16, 185, 129, 0.10)", "rgba(16, 185, 129, 0.35)", "✅ Done"
                elif stg["status"] == "in_progress":
                    s_color, s_bg, s_border, s_icon = "#A78BFA", "rgba(139, 92, 246, 0.12)", "rgba(139, 92, 246, 0.35)", "⚡ In Progress"
                else:
                    s_color, s_bg, s_border, s_icon = "#94A3B8", "rgba(255, 255, 255, 0.02)", "rgba(255, 255, 255, 0.08)", "⏳ Pending"

                with stage_cols[idx]:
                    st.markdown(f"""
                    <div style='background: {s_bg}; border: 1px solid {s_border}; border-radius: 10px; padding: 10px; min-height: 92px;'>
                        <div style='font-size: 0.72rem; color: {s_color}; font-weight: 700;'>STAGE {stg['number']} &bull; {s_icon}</div>
                        <div style='font-size: 0.85rem; color: #F8FAFC; font-weight: 700; margin: 3px 0;'>{stg['title']}</div>
                        <div style='font-size: 0.74rem; color: #CBD5E1; line-height: 1.3;'>{stg['detail']}</div>
                    </div>
                    """, unsafe_allow_html=True)

            next_stg = readiness_data["next_step"]
            next_assess_tab = None
            if next_stg["page"] == "🎯 Assessment":
                next_assess_tab = "🧭 3. Career Discovery" if has_calibrated_profile else ("📝 2. Career Assessment" if active_assessment else "👤 1. Profile Setup")
            st.write("")
            st.button(
                f"➡️ Next Recommended Step — Stage {next_stg['number']}: {next_stg['title']}",
                key="btn_next_journey_stage",
                on_click=go_to_page,
                args=(next_stg["page"], target_career_name if next_stg["page"] == "📚 Roadmap" else None, next_assess_tab),
                use_container_width=True,
                type="primary",
            )

        # MAIN DASHBOARD GRID
        col_left, col_right = st.columns([1.8, 1])

        with col_left:
            # SKILL GAP SUMMARY (only populated once a target career is pinned)
            if top_match:
                gap_info = top_match.get("skills_gap", {"already_have": [], "need_to_learn": []})
                already_badges = (
                    "".join([f"<span class='badge-have'>{s}</span>" for s in gap_info["already_have"]])
                    if gap_info["already_have"]
                    else "<span style='color:#94A3B8; font-size:0.85rem;'>No matching skills recorded yet. Update your skills in Assessment or Skill Gap.</span>"
                )
                need_badges = (
                    "".join([f"<span class='badge-need'>{s}</span>" for s in gap_info["need_to_learn"]])
                    if gap_info["need_to_learn"]
                    else "<span style='color:#34D399; font-size:0.85rem;'>All core skills for this track are covered!</span>"
                )
                st.markdown(f"""
                <div class='glass-card'>
                    <div style='display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px;'>
                        <h3 style='margin: 0; color: #F8FAFC;'>🧠 Skill Gap — {target_career_name}</h3>
                        <span style='color: #34D399; font-weight: 700; font-size: 0.9rem;'>Skill Completion: {skill_comp_pct}%</span>
                    </div>
                    <div style='background: rgba(255, 255, 255, 0.08); border-radius: 999px; height: 10px; width: 100%; margin-bottom: 16px; overflow: hidden;'>
                        <div style='background: linear-gradient(90deg, #8B5CF6, #10B981); height: 100%; width: {skill_comp_pct}%;'></div>
                    </div>
                    <div style='margin-bottom: 12px;'>
                        <div style='font-size: 0.85rem; color: #CBD5E1; font-weight: 600; margin-bottom: 4px;'>✅ Acquired Skills ({len(gap_info['already_have'])}):</div>
                        <div>{already_badges}</div>
                    </div>
                    <div>
                        <div style='font-size: 0.85rem; color: #CBD5E1; font-weight: 600; margin-bottom: 4px;'>📚 Missing Skills to Learn ({len(gap_info['need_to_learn'])}):</div>
                        <div>{need_badges}</div>
                    </div>
                </div>
                """, unsafe_allow_html=True)
            else:
                st.markdown("""
                <div class='glass-card'>
                    <h3 style='margin: 0 0 8px 0; color: #F8FAFC;'>🧠 Skill Gap Analysis</h3>
                    <p style='color: #94A3B8; font-size: 0.88rem; margin: 0;'>Complete your assessment and explicitly select a Target Career to inspect your personalized skill gap.</p>
                </div>
                """, unsafe_allow_html=True)

            # REAL SAVED LEARNING ROADMAP PREVIEW
            if top_match and roadmap_summary and roadmap_summary["weeks"]:
                preview_weeks = roadmap_summary["weeks"][:4]
                grid_cols = len(preview_weeks)
                week_cards_html = ""
                for w in preview_weeks:
                    if w["status"] == "completed":
                        w_bg, w_border, w_color, w_label = "rgba(16, 185, 129, 0.1)", "rgba(16, 185, 129, 0.3)", "#34D399", f"✓ {w['done_count']}/{w['total_count']} Done"
                    elif w["status"] == "in_progress":
                        w_bg, w_border, w_color, w_label = "rgba(139, 92, 246, 0.12)", "rgba(139, 92, 246, 0.35)", "#A78BFA", f"⚡ {w['done_count']}/{w['total_count']} Done"
                    else:
                        w_bg, w_border, w_color, w_label = "rgba(255, 255, 255, 0.02)", "rgba(255, 255, 255, 0.06)", "#94A3B8", f"⏳ 0/{w['total_count']} Tasks"

                    week_cards_html += f"""
                    <div style='background: {w_bg}; border: 1px solid {w_border}; padding: 12px; border-radius: 12px;'>
                        <div style='color: {w_color}; font-weight: 700; font-size: 0.85rem;'>Week {w['week_number']}</div>
                        <div style='font-size: 0.78rem; color: #F8FAFC; margin-top: 4px;'>{w['focus_area']}</div>
                        <div style='color: {w_color}; font-size: 0.75rem; margin-top: 6px;'>{w_label}</div>
                    </div>"""

                ver_badge = f"v{latest_career_res.get('version', 1)}" if latest_career_res else "v1"
                st.markdown(f"""
                <div class='glass-card'>
                    <div style='display: flex; justify-content: space-between; align-items: center; margin-bottom: 14px;'>
                        <h3 style='margin: 0; color: #F8FAFC;'>📚 Active Roadmap ({ver_badge} &bull; {roadmap_summary['total_weeks']} Weeks)</h3>
                        <span style='color: #34D399; font-size: 0.85rem; font-weight: 700;'>{roadmap_summary['completed_tasks']}/{roadmap_summary['total_tasks']} Tasks ({int(round(roadmap_summary['progress_pct']))}%)</span>
                    </div>
                    <div style='display: grid; grid-template-columns: repeat({grid_cols}, 1fr); gap: 10px; text-align: center;'>
                        {week_cards_html}
                    </div>
                </div>
                """, unsafe_allow_html=True)
            else:
                rm_empty_msg = (
                    f"No roadmap generated yet for <b style='color:#F8FAFC;'>{target_career_name}</b>. Open the Roadmap page whenever you're ready to create one."
                    if top_match
                    else "Select a Target Career first, then generate your personalized 30/60/90-day learning roadmap on demand."
                )
                st.markdown(f"""
                <div class='glass-card'>
                    <div style='display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px;'>
                        <h3 style='margin: 0; color: #F8FAFC;'>📚 Personalized Learning Roadmap</h3>
                        <span style='color: #94A3B8; font-size: 0.82rem;'>Not Created Yet</span>
                    </div>
                    <p style='color: #94A3B8; font-size: 0.88rem; margin: 0;'>{rm_empty_msg}</p>
                </div>
                """, unsafe_allow_html=True)

            # QUICK ACTIONS (USER-TRIGGERED NAVIGATION)
            st.markdown("### ⚡ Quick Actions")
            qa1, qa2, qa3, qa4 = st.columns(4)
            with qa1:
                st.button("📄 Resume Audit", key="qa_resume", on_click=go_to_page, args=("📄 Resume Analyzer",))
            with qa2:
                st.button("🎤 Mock Interview", key="qa_interview", on_click=go_to_page, args=("🎤 Mock Interview",))
            with qa3:
                st.button("📚 View Roadmap", key="qa_roadmap", on_click=go_to_page, args=("📚 Roadmap", target_career_name))
            with qa4:
                st.button("⚖️ Compare Roles", key="qa_compare", on_click=go_to_page, args=("⚖️ Career Comparison",))

            # AI CAREER ASSISTANT CHAT CARD
            st.markdown("""
            <div class='glass-card' style='margin-top: 14px;'>
                <div style='display: flex; align-items: center; justify-content: space-between; margin-bottom: 4px;'>
                    <div>
                        <h3 style='margin: 0; color: #F8FAFC; font-size: 1.2rem;'>🤖 AI Career Assistant</h3>
                        <p style='margin: 2px 0 0 0; font-size: 0.82rem; color: #94A3B8;'>Ask questions anytime—grounded in your saved profile &amp; target goal</p>
                    </div>
                    <span class='badge-have'>Ready</span>
                </div>
            </div>
            """, unsafe_allow_html=True)

            chat_history = database.get_chat_history(username)
            if not chat_history:
                st.markdown("""
                <div style='background: rgba(255, 255, 255, 0.02); border-radius: 12px; padding: 14px; margin-bottom: 12px; border: 1px solid rgba(139, 92, 246, 0.2);'>
                    <span style='color: #A78BFA; font-weight: 700;'>🤖 AI Assistant:</span>
                    <p style='margin: 4px 0 0 0; color: #CBD5E1; font-size: 0.92rem;'>Ask me anything about career tracks, skill priorities, resumes, or interviews whenever you're ready.</p>
                </div>
                """, unsafe_allow_html=True)
            else:
                for msg in chat_history[-4:]:
                    with st.chat_message(msg["role"]):
                        st.write(msg["content"])

            profile_ctx = {
                "name": st.session_state.name,
                "logic": logic if logic is not None else "Not yet assessed",
                "creativity": creativity if creativity is not None else "Not yet assessed",
                "communication": communication if communication is not None else "Not yet assessed",
                "skills": user_skills if user_skills else "None entered yet",
                "recommended_career": target_career_name if target_career_name else "Not selected yet",
                "match_percentage": top_match["match_percentage"] if top_match else 0,
            }

            user_input_text = st.chat_input("Tell me about your interests, goals, or career questions...")
            if user_input_text:
                with st.chat_message("user"):
                    st.write(user_input_text)
                with st.chat_message("assistant"):
                    with st.spinner("AI is analyzing your query..."):
                        reply = ai_chat.generate_chat_response(username, user_input_text, chat_history, profile_ctx)
                        if reply.startswith("⚠️"):
                            st.warning(reply)
                        else:
                            st.write(reply)
                            database.add_user_xp(username, 20)
                            speak_ai(reply)
                            st.rerun()

        with col_right:
            # TARGET CAREER MATCH CIRCLE CARD
            if top_match:
                match_pct = int(round(top_match['match_percentage']))
                st.markdown(f"""
                <div class='glass-card' style='text-align: center;'>
                    <h4 style='margin-top: 0; color: #F8FAFC;'>📌 Pinned Target Track</h4>
                    <div class='score-circle' style='--percentage: {match_pct}%; margin: 16px auto;'>
                        <span>{match_pct}%</span>
                    </div>
                    <div style='font-weight: 700; font-size: 1.1rem; color: #A78BFA;'>{target_career_name}</div>
                    <p style='font-size: 0.82rem; color: #94A3B8; margin-top: 4px;'>Based strictly on your saved profile &amp; assessment.</p>
                </div>
                """, unsafe_allow_html=True)
            else:
                st.markdown("""
                <div class='glass-card' style='text-align: center;'>
                    <h4 style='margin-top: 0; color: #F8FAFC;'>🎯 Target Career</h4>
                    <div style='font-size: 1.05rem; font-weight: 700; color: #A78BFA; margin: 16px 0;'>None Selected Yet</div>
                    <p style='font-size: 0.82rem; color: #94A3B8; margin-bottom: 0;'>Complete your assessment and explicitly pin a target career to anchor your journey.</p>
                </div>
                """, unsafe_allow_html=True)

            # VOICE ASSISTANT CARD
            st.markdown("""
            <div class='glass-card'>
                <div style='display: flex; align-items: center; justify-content: space-between; margin-bottom: 8px;'>
                    <div style='font-weight: 700; color: #F8FAFC; font-size: 0.95rem;'>🎤 Voice Assistant</div>
                    <span style='color: #34D399; font-size: 0.8rem; font-weight: 600;'>● Ready</span>
                </div>
                <p style='font-size: 0.8rem; color: #94A3B8; margin-bottom: 10px;'>Dictate queries using browser speech recognition.</p>
            </div>
            """, unsafe_allow_html=True)
            voice_chat_dash = voice_input_component(key=f"voice_dash_dictate_{username}")
            if voice_chat_dash:
                with st.spinner("Processing spoken input..."):
                    reply = ai_chat.generate_chat_response(username, voice_chat_dash, chat_history, profile_ctx)
                    if reply.startswith("⚠️"):
                        st.warning(reply)
                    else:
                        database.add_user_xp(username, 20)
                        speak_ai(reply)
                        st.rerun()

            # TOP CAREER MATCHES LIST (ONLY WHEN CALIBRATED)
            if has_calibrated_profile and matches:
                st.markdown("<div class='glass-card'><h4 style='margin-top:0; color:#F8FAFC;'>💼 Top Career Matches</h4>", unsafe_allow_html=True)
                for m in matches[:5]:
                    pct = int(round(m['match_percentage']))
                    pin_tag = " 📌" if m['career_name'] == target_career_name else ""
                    st.markdown(f"""
                    <div style='margin-bottom: 10px;'>
                        <div style='display: flex; justify-content: space-between; font-size: 0.85rem; font-weight: 600; color: #CBD5E1; margin-bottom: 3px;'>
                            <span>🤖 {m['career_name']}{pin_tag}</span>
                            <span style='color: #34D399;'>{pct}%</span>
                        </div>
                        <div style='background: rgba(255, 255, 255, 0.08); border-radius: 999px; height: 6px; width: 100%; overflow: hidden;'>
                            <div style='background: linear-gradient(90deg, #8B5CF6, #10B981); height: 100%; width: {pct}%;'></div>
                        </div>
                    </div>
                    """, unsafe_allow_html=True)
                st.markdown("</div>", unsafe_allow_html=True)
            else:
                st.markdown("""
                <div class='glass-card'>
                    <h4 style='margin-top:0; color:#F8FAFC;'>💼 Career Matches</h4>
                    <p style='color:#94A3B8; font-size:0.84rem; margin:0;'>Complete your Profile Setup or Career Assessment to unlock personalized career matches.</p>
                </div>
                """, unsafe_allow_html=True)

            # RECOMMENDED COURSES CARD (ONLY WHEN TARGET SELECTED)
            if target_career_name:
                rec_courses = utils.get_recommended_courses_for_career(target_career_name)
                courses_html = ""
                for c in rec_courses:
                    courses_html += f"""<a href="{c['link']}" target="_blank" rel="noopener noreferrer" style="text-decoration: none; display: block; padding: 10px 12px; margin-bottom: 8px; background: rgba(255, 255, 255, 0.03); border: 1px solid rgba(255, 255, 255, 0.08); border-radius: 10px; transition: all 0.2s ease;">
<div style="display: flex; justify-content: space-between; align-items: center;">
<div style="font-weight: 700; color: #A78BFA; font-size: 0.88rem;">{c['title']}</div>
<span style="color: #34D399; font-size: 0.82rem; font-weight: 700;">↗</span>
</div>
<div style="color: #94A3B8; font-size: 0.76rem; margin-top: 3px; display: flex; justify-content: space-between; align-items: center;">
<span>{c['instructor']}</span>
<span style="background: rgba(139, 92, 246, 0.15); color: #C4B5FD; padding: 1px 6px; border-radius: 4px; font-size: 0.68rem; font-weight: 600;">{c['platform']}</span>
</div>
</a>"""

                st.markdown(f"""<div class='glass-card'>
<div style='display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px;'>
<h4 style='margin: 0; color: #F8FAFC;'>🎓 Courses for {target_career_name}</h4>
<span style='font-size: 0.72rem; color: #34D399; background: rgba(16, 185, 129, 0.1); padding: 2px 8px; border-radius: 8px; border: 1px solid rgba(16, 185, 129, 0.25); font-weight: 600;'>Visit Course ↗</span>
</div>
{courses_html}
</div>""", unsafe_allow_html=True)

            # MOTIVATIONAL QUOTE CARD
            if "quote_offset" not in st.session_state:
                st.session_state.quote_offset = 0

            user_quote = utils.get_quote_for_user(username, st.session_state.quote_offset)

            st.markdown(f"""
            <div class='glass-card' style='background: linear-gradient(135deg, rgba(139, 92, 246, 0.08), rgba(16, 185, 129, 0.08)) !important;'>
                <div style='font-style: italic; color: #CBD5E1; font-size: 0.88rem; line-height: 1.5;'>
                    "{user_quote['quote']}"
                </div>
                <div style='display: flex; justify-content: space-between; align-items: center; margin-top: 10px;'>
                    <span style='font-size: 0.72rem; color: #94A3B8;'>Daily Wisdom for @{username}</span>
                    <span style='color: #34D399; font-weight: 600; font-size: 0.8rem;'>— {user_quote['author']}</span>
                </div>
            </div>
            """, unsafe_allow_html=True)

            if st.button("🔄 Next Quote", key="btn_next_quote", help="Cycle to another inspirational quote"):
                st.session_state.quote_offset += 1
                st.rerun()

# =========================================================
# PAGE 2: 💬 AI CAREER CHAT
# =========================================================
elif page == "💬 AI Career Chat":
    st.subheader("💬 AI Career Assistant")
    st.info("Stateful conversation with Gemini. History is persisted in SQLite strictly for your account.")
    
    if st.button("Clear Chat Log"):
        database.clear_chat_history(username)
        st.success("Chat history cleared!")
        st.rerun()

    st.write("##### 🎙️ Dictate Chat Message Directly")
    voice_chat_text = voice_input_component(key=f"voice_chat_page_{username}")

    chat_history = database.get_chat_history(username)
    for msg in chat_history:
        with st.chat_message(msg["role"]):
            st.write(msg["content"])

    profile_ctx = {
        "name": st.session_state.name,
        "logic": logic if logic is not None else "Not yet assessed",
        "creativity": creativity if creativity is not None else "Not yet assessed",
        "communication": communication if communication is not None else "Not yet assessed",
        "skills": user_skills if user_skills else "None entered yet",
        "recommended_career": target_career_name if target_career_name else "Not selected yet",
        "match_percentage": top_match["match_percentage"] if top_match else 0
    }

    user_prompt = None
    if voice_chat_text:
        user_prompt = voice_chat_text

    chat_text_input = st.chat_input("Ask any career, salary, skill, or interview question...")
    if chat_text_input:
        user_prompt = chat_text_input

    if user_prompt:
        with st.chat_message("user"):
            st.write(user_prompt)

        with st.chat_message("assistant"):
            with st.spinner("AI Assistant is formulating a response..."):
                reply = ai_chat.generate_chat_response(username, user_prompt, chat_history, profile_ctx)
                if reply.startswith("⚠️"):
                    st.warning(reply)
                else:
                    st.write(reply)
                    database.add_user_xp(username, 20)
                    speak_ai(reply)
                    st.rerun()

# =========================================================
# PAGE 3: 🎯 PROFILE SETUP, ASSESSMENT & CAREER DISCOVERY
# =========================================================
elif page == "🎯 Assessment":
    stage_options = ["👤 1. Profile Setup", "📝 2. Career Assessment", "🧭 3. Career Discovery"]
    stage_key = f"assess_stage_{username}"
    pending_stage_key = f"_pending_assess_stage_{username}"
    if pending_stage_key in st.session_state:
        pending_val = st.session_state.pop(pending_stage_key)
        if pending_val in stage_options:
            st.session_state[stage_key] = pending_val

    if stage_key not in st.session_state or st.session_state[stage_key] not in stage_options:
        if has_calibrated_profile and not is_pinned:
            st.session_state[stage_key] = "🧭 3. Career Discovery"
        elif active_assessment and active_assessment.get("status") == "in_progress":
            st.session_state[stage_key] = "📝 2. Career Assessment"
        else:
            st.session_state[stage_key] = "👤 1. Profile Setup"

    st.subheader("🎯 Career Discovery Journey")
    st.caption("Complete these three stages at your own pace—nothing is pre-filled or assumed.")
    active_stage = st.radio(
        "Journey Stage",
        stage_options,
        key=stage_key,
        horizontal=True,
        label_visibility="collapsed",
    )

    subject_options = [
        "Coding", "Mathematics", "Design", "Strategy", "Security",
        "Hardware", "Humanities", "Leadership", "Finance", "Teaching", "Physical Training"
    ]
    edu_options = [
        "", "High School / 12th", "Undergraduate Student",
        "Graduate / Bachelor's", "Postgraduate / Master's",
        "Working Professional", "Career Switcher"
    ]
    study_style_options = [
        "", "Hands-on Projects", "Balanced (Theory + Practice)",
        "Theory & Reading First", "Video & Guided Courses"
    ]

    # ---------------------------------------------------------
    # STAGE 1: VOLUNTARY PERSONAL PROFILE SETUP
    # ---------------------------------------------------------
    if active_stage == "👤 1. Profile Setup":
        with st.container(border=True):
            st.markdown(
                "<div style='background: rgba(139,92,246,0.08); border: 1px solid rgba(139,92,246,0.24); "
                "border-radius: 10px; padding: 10px 14px; margin-bottom: 14px; font-size: 0.88rem; color: #CBD5E1;'>"
                "<strong style='color:#A78BFA;'>All profile fields are optional.</strong> "
                "Share your background and goals to personalize your experience, or skip directly to the Career Assessment."
                "</div>",
                unsafe_allow_html=True,
            )

            col_bg1, col_bg2 = st.columns(2)
            with col_bg1:
                edu_idx = edu_options.index(education_level) if education_level in edu_options else 0
                p_edu = st.selectbox(
                    "Educational Background (Optional)",
                    edu_options,
                    index=edu_idx,
                    format_func=lambda x: "Skip / Prefer not to say" if x == "" else x,
                    key=f"prof_edu_{username}",
                )
            with col_bg2:
                work_choices = ["Not Specified", "Remote", "Office", "Hybrid"]
                cur_w = preferences.get("work_style", "Not Specified")
                p_work = st.selectbox(
                    "Preferred Work Environment (Optional)",
                    work_choices,
                    index=work_choices.index(cur_w) if cur_w in work_choices else 0,
                    key=f"prof_work_{username}",
                )

            col_sk1, col_sk2 = st.columns(2)
            with col_sk1:
                p_skills = st.text_input(
                    "Current Skills (Optional, comma-separated)",
                    value=user_skills,
                    placeholder="e.g., Python, SQL, Communication, Excel, Accounting...",
                    key=f"prof_skills_{username}",
                )
            with col_sk2:
                cur_interests = [s for s in preferences.get("fav_subjects", []) if s in subject_options]
                p_interests = st.multiselect(
                    "Areas of Interest (Optional)",
                    subject_options,
                    default=cur_interests,
                    placeholder="Select any technical or non-technical interests...",
                    key=f"prof_interests_{username}",
                )

            col_h, col_ls = st.columns(2)
            with col_h:
                hrs_options = [None, 5, 10, 15, 20, 30]
                cur_hrs = weekly_hours if weekly_hours in hrs_options else None
                p_hrs = st.selectbox(
                    "Weekly Learning Time (Optional)",
                    hrs_options,
                    index=hrs_options.index(cur_hrs),
                    format_func=lambda x: "Not specified" if x is None else f"~{x} hours / week",
                    key=f"prof_hrs_{username}",
                )
            with col_ls:
                ls_idx = study_style_options.index(learning_style) if learning_style in study_style_options else 0
                p_lstyle = st.selectbox(
                    "Preferred Learning Style (Optional)",
                    study_style_options,
                    index=ls_idx,
                    format_func=lambda x: "Not specified" if x == "" else x,
                    key=f"prof_ls_{username}",
                )

            p_goals = st.text_area(
                "Career Goals (Optional)",
                value=career_goals,
                height=80,
                placeholder="What kind of role, industry, or exam milestone are you aiming for?",
                key=f"prof_goals_{username}",
            )

            col_b1, col_b2 = st.columns(2)
            with col_b1:
                if st.button("💾 Save Profile & Continue to Assessment →", type="primary", use_container_width=True, key=f"prof_save_{username}"):
                    updated_pref = dict(preferences)
                    if p_work != "Not Specified":
                        updated_pref["work_style"] = p_work
                    else:
                        updated_pref.pop("work_style", None)
                    updated_pref["fav_subjects"] = p_interests
                    database.update_user_profile(
                        username,
                        st.session_state.name,
                        p_skills.strip(),
                        logic,
                        creativity,
                        communication,
                        updated_pref,
                        education_level=p_edu,
                        career_goals=p_goals.strip(),
                        weekly_hours=p_hrs,
                        learning_style=p_lstyle,
                    )
                    st.session_state[pending_stage_key] = "📝 2. Career Assessment"
                    st.success("Profile saved to your account!")
                    st.rerun()
            with col_b2:
                if st.button("Skip to Assessment →", use_container_width=True, key=f"prof_skip_{username}"):
                    database.set_journey_started(username, True)
                    st.session_state[pending_stage_key] = "📝 2. Career Assessment"
                    st.rerun()

    # ---------------------------------------------------------
    # STAGE 2: PROGRESSIVE, RESUMABLE 3-STEP ASSESSMENT
    # ---------------------------------------------------------
    elif active_stage == "📝 2. Career Assessment":
        draft_data = active_assessment.get("answers", {}) if active_assessment else {}
        step_key = f"assess_step_{username}"
        if step_key not in st.session_state:
            st.session_state[step_key] = active_assessment.get("current_step", 1) if (active_assessment and active_assessment.get("status") == "in_progress") else 1

        cur_step = st.session_state[step_key]
        step_titles = {
            1: "Self-Reflection",
            2: "Interests, Skills & Work Style",
            3: "Review & Discover Careers",
        }
        status_pill = ""
        if active_assessment and active_assessment.get("status") == "in_progress":
            status_pill = "<span class='badge-need' style='margin:0; padding:3px 10px; font-size:0.76rem;'>📌 Resuming saved draft</span>"
        elif completed_assessment:
            status_pill = "<span class='badge-have' style='margin:0; padding:3px 10px; font-size:0.76rem;'>✅ Completed (retake or update anytime)</span>"

        rating_opts = [None] + list(range(1, 11))
        saved_logic = draft_data.get("logic", logic)
        saved_creat = draft_data.get("creativity", creativity)
        saved_comm = draft_data.get("communication", communication)

        with st.container(border=True):
            st.markdown(
                f"<div style='display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:6px;'>"
                f"<div style='font-size:1.05rem; font-weight:700; color:#F8FAFC;'>"
                f"Step {cur_step} of 3 &mdash; {step_titles.get(cur_step, '')}</div>"
                f"{status_pill}"
                f"</div>",
                unsafe_allow_html=True,
            )
            st.progress(cur_step / 3.0)

            if cur_step == 1:
                st.caption("Rate how confident you feel in each area today (1 = beginner/low, 10 = very strong).")

                a_logic = st.selectbox(
                    "Logical Thinking & Analytical Problem Solving",
                    rating_opts,
                    index=rating_opts.index(saved_logic) if saved_logic in rating_opts else 0,
                    format_func=lambda x: "Select rating (1–10)..." if x is None else f"{x} / 10",
                    key=f"a_logic_{username}",
                )
                a_creat = st.selectbox(
                    "Creativity, Design & Open-Ended Innovation",
                    rating_opts,
                    index=rating_opts.index(saved_creat) if saved_creat in rating_opts else 0,
                    format_func=lambda x: "Select rating (1–10)..." if x is None else f"{x} / 10",
                    key=f"a_creat_{username}",
                )
                a_comm = st.selectbox(
                    "Communication, Writing & Interpersonal Skills",
                    rating_opts,
                    index=rating_opts.index(saved_comm) if saved_comm in rating_opts else 0,
                    format_func=lambda x: "Select rating (1–10)..." if x is None else f"{x} / 10",
                    key=f"a_comm_{username}",
                )

                col_s1a, col_s1b, col_s1c = st.columns(3)
                with col_s1a:
                    if st.button("← Back to Profile", use_container_width=True, key=f"s1_back_{username}"):
                        st.session_state[pending_stage_key] = "👤 1. Profile Setup"
                        st.rerun()
                with col_s1b:
                    if st.button("💾 Save Draft", use_container_width=True, key=f"s1_draft_{username}"):
                        payload = dict(draft_data)
                        payload.update({"logic": a_logic, "creativity": a_creat, "communication": a_comm})
                        database.save_assessment_state(username, 1, payload, status="in_progress")
                        st.success("Draft saved to your account. You can resume anytime.")
                with col_s1c:
                    if st.button("Next Step →", type="primary", use_container_width=True, key=f"s1_next_{username}"):
                        if a_logic is None or a_creat is None or a_comm is None:
                            st.warning("Please select a rating (1–10) for all three traits before continuing.")
                        else:
                            payload = dict(draft_data)
                            payload.update({"logic": a_logic, "creativity": a_creat, "communication": a_comm})
                            database.save_assessment_state(username, 2, payload, status="in_progress")
                            st.session_state[step_key] = 2
                            st.rerun()

            elif cur_step == 2:
                st.caption("Select the domains and working style that fit you best (supports both technical and non-technical paths).")

                s2_skills = st.text_input(
                    "Skills You Currently Have (comma-separated, optional)",
                    value=draft_data.get("skills", user_skills),
                    placeholder="e.g., Python, SQL, Public Speaking, Polity, Financial Accounting...",
                    key=f"a_skills_{username}",
                )
                default_subj = [s for s in draft_data.get("fav_subjects", preferences.get("fav_subjects", [])) if s in subject_options]
                s2_subjects = st.multiselect(
                    "Focus Areas That Excite You",
                    subject_options,
                    default=default_subj,
                    placeholder="Choose one or more areas...",
                    key=f"a_subj_{username}",
                )
                col_w2, col_p2 = st.columns(2)
                with col_w2:
                    work_opts_a = ["Not Specified", "Remote", "Office", "Hybrid"]
                    cur_wa = draft_data.get("work_style", preferences.get("work_style", "Not Specified"))
                    s2_work = st.selectbox(
                        "Preferred Work Environment",
                        work_opts_a,
                        index=work_opts_a.index(cur_wa) if cur_wa in work_opts_a else 0,
                        key=f"a_work_{username}",
                    )
                with col_p2:
                    prog_opts = ["Select...", "None", "Beginner", "Intermediate", "Expert"]
                    cur_prog = draft_data.get("programming_exp", preferences.get("programming_exp", "Select..."))
                    s2_prog = st.selectbox(
                        "Programming / Technical Experience",
                        prog_opts,
                        index=prog_opts.index(cur_prog) if cur_prog in prog_opts else 0,
                        key=f"a_prog_{username}",
                    )

                yn_opts = ["Select...", "Yes", "No"]
                def _yn_idx(key_name):
                    val = draft_data.get(key_name, preferences.get(key_name))
                    if val is True:
                        return 1
                    if val is False and key_name in draft_data or (key_name in preferences and preferences.get(key_name) is False):
                        return 2
                    return 0

                col_yn1, col_yn2 = st.columns(2)
                with col_yn1:
                    s2_math = st.selectbox("Enjoy quantitative / math problems?", yn_opts, index=_yn_idx("interest_math"), key=f"a_math_{username}")
                    s2_team = st.selectbox("Prefer collaborative teamwork?", yn_opts, index=_yn_idx("team_work"), key=f"a_team_{username}")
                with col_yn2:
                    s2_speak = st.selectbox("Comfortable with public speaking?", yn_opts, index=_yn_idx("public_speaking"), key=f"a_speak_{username}")
                    s2_lead = st.selectbox("Interested in leadership / strategy roles?", yn_opts, index=_yn_idx("leadership_interest"), key=f"a_lead_{username}")

                def _build_s2_payload():
                    payload = dict(draft_data)
                    payload.update({
                        "skills": s2_skills.strip(),
                        "fav_subjects": s2_subjects,
                        "work_style": s2_work,
                        "programming_exp": s2_prog if s2_prog != "Select..." else None,
                        "interest_math": True if s2_math == "Yes" else (False if s2_math == "No" else None),
                        "public_speaking": True if s2_speak == "Yes" else (False if s2_speak == "No" else None),
                        "team_work": True if s2_team == "Yes" else (False if s2_team == "No" else None),
                        "leadership_interest": True if s2_lead == "Yes" else (False if s2_lead == "No" else None),
                    })
                    return payload

                col_s2a, col_s2b, col_s2c = st.columns(3)
                with col_s2a:
                    if st.button("← Back", use_container_width=True, key=f"s2_back_{username}"):
                        database.save_assessment_state(username, 1, _build_s2_payload(), status="in_progress")
                        st.session_state[step_key] = 1
                        st.rerun()
                with col_s2b:
                    if st.button("💾 Save Draft", use_container_width=True, key=f"s2_draft_{username}"):
                        database.save_assessment_state(username, 2, _build_s2_payload(), status="in_progress")
                        st.success("Draft saved at Step 2. You can resume anytime.")
                with col_s2c:
                    if st.button("Next: Review →", type="primary", use_container_width=True, key=f"s2_next_{username}"):
                        if not s2_subjects:
                            st.warning("Please choose at least one focus area so recommendations reflect your interests.")
                        else:
                            database.save_assessment_state(username, 3, _build_s2_payload(), status="in_progress")
                            st.session_state[step_key] = 3
                            st.rerun()

            else:
                st.caption("Confirm your selections below before generating your personalized career matches.")
                rev_logic = draft_data.get("logic", logic)
                rev_creat = draft_data.get("creativity", creativity)
                rev_comm = draft_data.get("communication", communication)
                rev_skills = draft_data.get("skills") if draft_data.get("skills") is not None else user_skills
                rev_subj = ", ".join(draft_data.get("fav_subjects", [])) or "None selected"
                rev_work = draft_data.get("work_style") or preferences.get("work_style") or "Not Specified"
                rev_prog = draft_data.get("programming_exp") or preferences.get("programming_exp") or "Not specified"

                def _fmt_rating(val):
                    return f"{val}/10" if val is not None else "Not set"

                def _fmt_yn(val):
                    return "Yes" if val is True else ("No" if val is False else "Not specified")

                st.markdown(f"""
<div style='display:grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap:12px; margin: 10px 0 16px 0;'>
<div style='background: rgba(255,255,255,0.03); border: 1px solid rgba(255,255,255,0.08); border-radius: 10px; padding: 12px 14px;'>
<div style='color:#A78BFA; font-size:0.76rem; font-weight:700; text-transform:uppercase; margin-bottom:6px;'>Traits &amp; Skills</div>
<div style='color:#CBD5E1; font-size:0.86rem; line-height:1.6;'>
<strong>Logic:</strong> {_fmt_rating(rev_logic)} &bull; <strong>Creativity:</strong> {_fmt_rating(rev_creat)} &bull; <strong>Communication:</strong> {_fmt_rating(rev_comm)}<br/>
<strong>Skills:</strong> {rev_skills or 'None entered'}
</div>
</div>
<div style='background: rgba(255,255,255,0.03); border: 1px solid rgba(255,255,255,0.08); border-radius: 10px; padding: 12px 14px;'>
<div style='color:#34D399; font-size:0.76rem; font-weight:700; text-transform:uppercase; margin-bottom:6px;'>Interests &amp; Work Style</div>
<div style='color:#CBD5E1; font-size:0.86rem; line-height:1.6;'>
<strong>Focus Areas:</strong> {rev_subj}<br/>
<strong>Environment:</strong> {rev_work} &bull; <strong>Programming:</strong> {rev_prog}<br/>
<strong>Math:</strong> {_fmt_yn(draft_data.get('interest_math'))} &bull; <strong>Speaking:</strong> {_fmt_yn(draft_data.get('public_speaking'))} &bull; <strong>Teamwork:</strong> {_fmt_yn(draft_data.get('team_work'))} &bull; <strong>Leadership:</strong> {_fmt_yn(draft_data.get('leadership_interest'))}
</div>
</div>
</div>
""", unsafe_allow_html=True)

                col_s3a, col_s3b = st.columns(2)
                with col_s3a:
                    if st.button("← Back to Step 2", use_container_width=True, key=f"s3_back_{username}"):
                        st.session_state[step_key] = 2
                        st.rerun()
                with col_s3b:
                    if st.button("✅ Complete Assessment & Discover Careers", type="primary", use_container_width=True, key=f"s3_submit_{username}"):
                        final_logic = draft_data.get("logic") or logic or 5
                        final_creat = draft_data.get("creativity") or creativity or 5
                        final_comm = draft_data.get("communication") or communication or 5
                        final_skills = draft_data.get("skills", user_skills)
                        new_pref = dict(preferences)
                        if draft_data.get("work_style") and draft_data.get("work_style") != "Not Specified":
                            new_pref["work_style"] = draft_data["work_style"]
                        new_pref["fav_subjects"] = draft_data.get("fav_subjects", [])
                        for k in ("programming_exp", "interest_math", "public_speaking", "team_work", "leadership_interest"):
                            if draft_data.get(k) is not None:
                                new_pref[k] = draft_data[k]
                        new_pref["assessment_completed"] = True

                        computed = recommendation.calculate_intelligent_recommendations(
                            final_logic, final_creat, final_comm, final_skills, new_pref
                        )
                        database.update_user_profile(
                            username, st.session_state.name, final_skills,
                            final_logic, final_creat, final_comm, new_pref
                        )
                        database.save_assessment_state(username, 3, draft_data, status="completed", computed_matches=computed[:10])
                        st.session_state[step_key] = 1
                        st.session_state[pending_stage_key] = "🧭 3. Career Discovery"
                        st.success("Assessment complete! Explore your matches below and choose your target career.")
                        st.rerun()

    # ---------------------------------------------------------
    # STAGE 3: CAREER DISCOVERY, EXPLANATIONS & EXPLICIT TARGET PINNING
    # ---------------------------------------------------------
    else:
        if not has_calibrated_profile:
            st.info("You haven't completed an assessment or saved profile interests yet. Complete your assessment first so recommendations reflect your real choices.")
            st.button("📝 Start / Resume Assessment", type="primary", on_click=go_to_page, args=("🎯 Assessment", None, "📝 2. Career Assessment"))
        else:
            if is_pinned:
                st.markdown(
                    f"<div class='glass-card' style='border-left: 4px solid #10B981; padding: 14px 18px !important; margin-bottom: 10px; color: #F8FAFC;'>"
                    f"<strong>📌 Confirmed Target Career:</strong> <span style='color:#34D399; font-weight:700;'>{target_career_name}</span> "
                    f"&mdash; Your Skill Gap, Learning Roadmap, and Readiness Index are synced to this target. You can switch anytime below."
                    f"</div>",
                    unsafe_allow_html=True,
                )
            else:
                st.markdown(
                    "<div class='glass-card' style='border-left: 4px solid #8B5CF6; padding: 14px 18px !important; margin-bottom: 10px; color: #F8FAFC;'>"
                    "<strong style='color:#A78BFA;'>Next Step — Confirm &amp; Pin Your Target Career:</strong> "
                    "Review your top career matches below and click <strong>Confirm &amp; Pin</strong> on the career you want to pursue. "
                    "Pinning unlocks your personalized <strong>Skill Gap Audit</strong>, <strong>AI Learning Roadmap</strong>, and <strong>Readiness Tracking</strong>."
                    "</div>",
                    unsafe_allow_html=True,
                )

            st.caption(
                "How Match % works: calculated across 4 equal pillars (25% each) — Cognitive & Trait Fit, "
                "Matched Skills, Focus & Work Preferences, and Collaboration / Soft Fit."
            )

            top_8 = matches[:8]
            for idx, m in enumerate(top_8):
                c_name = m["career_name"]
                reasons = recommendation.explain_career_match(c_name, logic, creativity, communication, user_skills, preferences, m)
                reasons_html = "".join([f"<li>{r}</li>" for r in reasons])
                have_skills = m.get("skills_gap", {}).get("already_have", [])
                need_skills = m.get("skills_gap", {}).get("need_to_learn", [])

                have_badges = "".join(
                    f"<span class='badge-have' style='padding:3px 10px; font-size:0.76rem; margin:2px 4px 2px 0;'>✓ {s}</span>"
                    for s in have_skills[:5]
                )
                if len(have_skills) > 5:
                    have_badges += f"<span style='color:#34D399; font-size:0.75rem;'>+{len(have_skills) - 5} more</span>"
                if not have_badges:
                    have_badges = "<span style='color:#94A3B8; font-size:0.78rem;'>None matched yet</span>"

                need_badges = "".join(
                    f"<span class='badge-need' style='padding:3px 10px; font-size:0.76rem; margin:2px 4px 2px 0;'>+ {s}</span>"
                    for s in need_skills[:5]
                )
                if len(need_skills) > 5:
                    need_badges += f"<span style='color:#A78BFA; font-size:0.75rem;'>+{len(need_skills) - 5} more</span>"
                if not need_badges:
                    need_badges = "<span style='color:#34D399; font-size:0.78rem;'>All core skills covered</span>"

                is_this_pinned = (pinned_career == c_name)
                border_col = "#10B981" if is_this_pinned else "#8B5CF6"
                pinned_tag = (
                    "<span class='badge-have' style='margin:0 0 0 8px; padding:2px 10px; font-size:0.72rem;'>"
                    "📌 ACTIVE TARGET</span>"
                    if is_this_pinned else ""
                )

                st.markdown(f"""
<div class='glass-card' style='border-left: 4px solid {border_col}; margin-bottom: 8px; padding: 18px 20px !important;'>
<div style='display:flex; justify-content:space-between; align-items:flex-start; flex-wrap:wrap; gap:10px;'>
<div>
<h4 style='margin:0; color:#F8FAFC; font-size:1.08rem;'>#{idx+1} {c_name}{pinned_tag}</h4>
<div style='font-size:0.82rem; color:#94A3B8; margin-top:4px;'>
💰 {m['salary']} &bull; 📈 Growth: {m['growth']} &bull; 🔥 Demand: {m['demand']} &bull; 🏢 {m['work_style']} &bull; ⚡ Difficulty: {m.get('difficulty', 'N/A')}
</div>
</div>
<div style='text-align:right;'>
<div style='font-size:1.45rem; font-weight:800; color:#34D399; line-height:1.1;'>{m['match_percentage']}%</div>
<div style='font-size:0.72rem; color:#94A3B8; text-transform:uppercase; letter-spacing:0.5px;'>Overall Match</div>
</div>
</div>
<ul style='margin:10px 0 12px 18px; color:#CBD5E1; font-size:0.86rem; line-height:1.5;'>{reasons_html}</ul>
<div style='display:grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap:10px; padding-top:10px; border-top:1px solid rgba(255,255,255,0.08);'>
<div>
<div style='font-size:0.73rem; color:#34D399; font-weight:700; text-transform:uppercase; margin-bottom:4px;'>Matched Skills ({len(have_skills)})</div>
<div>{have_badges}</div>
</div>
<div>
<div style='font-size:0.73rem; color:#A78BFA; font-weight:700; text-transform:uppercase; margin-bottom:4px;'>Skills to Learn ({len(need_skills)})</div>
<div>{need_badges}</div>
</div>
</div>
</div>
""", unsafe_allow_html=True)

                b_col1, b_col2 = st.columns([1.4, 1])
                with b_col1:
                    if is_this_pinned:
                        st.button(f"🧠 Go to Skill Gap for {c_name} →", key=f"disc_sg_{c_name}", type="primary", use_container_width=True, on_click=go_to_page, args=("🧠 Skill Gap",))
                    else:
                        if st.button(f"📌 Confirm & Pin Your Target Career: {c_name}", key=f"disc_pin_{c_name}", type="primary", use_container_width=True):
                            database.set_pinned_target_career(username, c_name)
                            st.success(f"Confirmed {c_name} as your Target Career! Personalized Skill Gap, Roadmap, and Readiness tracking are now unlocked.")
                            st.rerun()
                with b_col2:
                    if logic is not None and creativity is not None and communication is not None:
                        with st.expander("View Trait Radar"):
                            career_details = recommendation.career_engine.CAREERS_DB[c_name]
                            fig_r = dashboard.generate_plotly_radar(
                                {"logic": logic, "creativity": creativity, "communication": communication},
                                career_details["ideal_traits"],
                                c_name,
                            )
                            st.plotly_chart(fig_r, use_container_width=True)

            with st.expander("🔎 Or choose any of the 28 career tracks directly"):
                all_tracks = list(recommendation.career_engine.CAREERS_DB.keys())
                direct_pick = st.selectbox("Select Career Track", all_tracks, key=f"disc_direct_{username}")
                if st.button("📌 Confirm & Pin Selected Career", key=f"disc_direct_btn_{username}"):
                    database.set_pinned_target_career(username, direct_pick)
                    st.success(f"Confirmed {direct_pick} as your Target Career! Personalized Skill Gap, Roadmap, and Readiness tracking are now unlocked.")
                    st.rerun()

# =========================================================
# PAGE 4: 🧠 SKILL GAP
# =========================================================
elif page == "🧠 Skill Gap":
    st.subheader("🧠 Skill Gap Analysis")
    if not matches and not is_pinned:
        st.info("Select or discover a Target Career first so your skills can be compared against real role requirements.")
        st.button("🎯 Go to Career Discovery", type="primary", on_click=go_to_page, args=("🎯 Assessment", None, "🧭 3. Career Discovery" if has_calibrated_profile else "👤 1. Profile Setup"))
    else:
        career_names_sg = [m["career_name"] for m in matches] if matches else list(recommendation.career_engine.CAREERS_DB.keys())
        if target_career_name and target_career_name in career_names_sg:
            sg_default_idx = career_names_sg.index(target_career_name)
        else:
            sg_default_idx = 0
            if not is_pinned:
                st.warning("No target career is pinned yet. Preview any role below or pin one to track it across your journey.")

        selected_career = st.selectbox("Select Role to Analyze", career_names_sg, index=sg_default_idx, key=f"sg_role_{username}")
        if selected_career:
            c_data = next(x for x in matches if x["career_name"] == selected_career) if matches else recommendation.calculate_intelligent_recommendations(logic, creativity, communication, user_skills, preferences)[0]
            gap = c_data["skills_gap"]
            match_pct = c_data["match_percentage"]

            pin_col1, pin_col2 = st.columns([3, 1], vertical_alignment="center")
            with pin_col2:
                if pinned_career == selected_career:
                    st.success("📌 Pinned Target")
                else:
                    if st.button("📌 Pin Target", key=f"pin_from_skill_gap_{username}", use_container_width=True):
                        database.set_pinned_target_career(username, selected_career)
                        st.rerun()

            st.markdown(f"""
            <div class='glass-card' style='margin-bottom: 20px;'>
                <div style='display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 10px;'>
                    <div>
                        <span style='font-size: 0.85rem; color: #A78BFA; font-weight: 700; text-transform: uppercase; letter-spacing: 0.8px;'>Role Assessment</span>
                        <h3 style='margin: 4px 0 0 0; color: #F8FAFC; font-weight: 800;'>{selected_career}</h3>
                    </div>
                    <div style='text-align: right;'>
                        <span style='font-size: 0.85rem; color: #34D399; font-weight: 700; text-transform: uppercase;'>Match Alignment</span>
                        <div style='font-size: 1.8rem; font-weight: 800; color: #34D399; line-height: 1.1;'>{match_pct}%</div>
                    </div>
                </div>
            </div>
            """, unsafe_allow_html=True)

            have_badges = (
                "".join([f"<span class='badge-have'>{s}</span>" for s in gap["already_have"]])
                if gap["already_have"]
                else "<p style='color: #94A3B8; font-size: 0.88rem; font-style: italic; margin: 8px 0;'>No matching acquired skills recorded for this role yet.</p>"
            )
            need_badges = (
                "".join([f"<span class='badge-need'>{s}</span>" for s in gap["need_to_learn"]])
                if gap["need_to_learn"]
                else "<p style='color: #34D399; font-size: 0.88rem; font-style: italic; margin: 8px 0;'>🎉 You have recorded all key skills required for this role!</p>"
            )

            col_g1, col_g2 = st.columns(2)
            with col_g1:
                st.markdown(f"""
                <div class='glass-card' style='height: 100%; min-height: 180px;'>
                    <div style='display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px;'>
                        <h4 style='margin: 0; color: #34D399;'>✅ Your Provided Skills</h4>
                        <span style='background: rgba(16, 185, 129, 0.15); color: #34D399; padding: 2px 10px; border-radius: 12px; font-size: 0.78rem; font-weight: 700;'>
                            {len(gap["already_have"])} Skills
                        </span>
                    </div>
                    <div style='display: flex; flex-wrap: wrap; gap: 4px;'>{have_badges}</div>
                </div>
                """, unsafe_allow_html=True)

            with col_g2:
                st.markdown(f"""
                <div class='glass-card' style='height: 100%; min-height: 180px;'>
                    <div style='display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px;'>
                        <h4 style='margin: 0; color: #A78BFA;'>📚 Skills Still Needed</h4>
                        <span style='background: rgba(139, 92, 246, 0.15); color: #A78BFA; padding: 2px 10px; border-radius: 12px; font-size: 0.78rem; font-weight: 700;'>
                            {len(gap["need_to_learn"])} Skills
                        </span>
                    </div>
                    <div style='display: flex; flex-wrap: wrap; gap: 4px;'>{need_badges}</div>
                </div>
                """, unsafe_allow_html=True)

            st.markdown("<div style='height: 16px;'></div>", unsafe_allow_html=True)
            st.markdown("### ⚡ Update Your Skills")
            col_u1, col_u2 = st.columns([1.5, 1], gap="medium")
            with col_u1:
                if gap["need_to_learn"]:
                    skills_to_add = st.multiselect(
                        "Mark required skills you already possess:",
                        gap["need_to_learn"],
                        placeholder="Choose skills you already have...",
                        key=f"sg_add_ms_{username}_{selected_career}",
                    )
                    if st.button("✅ Save Selected Skills to My Profile", type="primary", key=f"sg_add_btn_{username}"):
                        if skills_to_add:
                            current_skills = [s.strip() for s in user_skills.split(",") if s.strip()]
                            for s in skills_to_add:
                                if s not in current_skills:
                                    current_skills.append(s)
                            database.update_user_profile(
                                username, st.session_state.name, ", ".join(current_skills),
                                logic, creativity, communication, preferences
                            )
                            st.success(f"Saved {len(skills_to_add)} skills to your profile!")
                            st.rerun()
                        else:
                            st.warning("Please select at least one skill to add.")
                else:
                    st.info("You already have all required skills for this role.")

            with col_u2:
                custom_skill = st.text_input("Add another skill:", placeholder="e.g. Python, SQL, Excel...", key=f"sg_custom_{username}")
                if st.button("➕ Add Custom Skill", key=f"sg_custom_btn_{username}"):
                    if custom_skill.strip():
                        current_skills = [s.strip() for s in user_skills.split(",") if s.strip()]
                        new_s = custom_skill.strip()
                        if new_s not in current_skills:
                            current_skills.append(new_s)
                            database.update_user_profile(
                                username, st.session_state.name, ", ".join(current_skills),
                                logic, creativity, communication, preferences
                            )
                            st.success(f"Added '{new_s}' to your profile!")
                            st.rerun()
                        else:
                            st.info(f"'{new_s}' is already in your profile.")
                    else:
                        st.warning("Please enter a skill name.")

            st.markdown("<div style='height: 12px;'></div>", unsafe_allow_html=True)
            st.button(
                f"🚀 Continue to Learning Roadmap for {selected_career} →",
                use_container_width=True,
                type="primary",
                on_click=go_to_page,
                args=("📚 Roadmap", selected_career),
            )

# =========================================================
# PAGE 5: 📚 PERSONALIZED LEARNING ROADMAP (VERSIONED)
# =========================================================
elif page == "📚 Roadmap":
    st.subheader("📚 Personalized Learning Roadmap")
    if not target_career_name and not matches:
        st.info("Select and confirm a Target Career first before generating a personalized roadmap.")
        st.button("🎯 Go to Career Discovery", type="primary", on_click=go_to_page, args=("🎯 Assessment", None, "🧭 3. Career Discovery" if has_calibrated_profile else "👤 1. Profile Setup"))
    else:
        career_list = [m["career_name"] for m in matches] if matches else list(recommendation.career_engine.CAREERS_DB.keys())
        default_role = st.session_state.get("target_roadmap_role") or target_career_name or career_list[0]
        target_idx = career_list.index(default_role) if default_role in career_list else 0
        selected_career = st.selectbox("Target Role for Curriculum", career_list, index=target_idx, key=f"rm_career_{username}")

        versions = database.get_roadmaps_for_career(username, selected_career)
        active_rm = next((v for v in versions if v["is_active"]), versions[0] if versions else None)

        if active_rm:
            # Show version switcher if multiple preserved versions exist
            if len(versions) > 1:
                ver_labels = {
                    v["id"]: f"Version {v['version']} ({v['duration_days']}-Day){' — Active' if v['is_active'] else ' — Archived'} ({v['created_at']})"
                    for v in versions
                }
                chosen_ver_id = st.selectbox(
                    "Saved Roadmap Versions",
                    [v["id"] for v in versions],
                    format_func=lambda vid: ver_labels[vid],
                    key=f"rm_ver_sel_{username}_{selected_career}",
                )
                if chosen_ver_id != active_rm["id"]:
                    if st.button("📌 Switch Active Version", key=f"rm_switch_ver_{username}"):
                        database.set_active_roadmap_version(username, selected_career, chosen_ver_id)
                        st.success("Switched active roadmap version!")
                        st.rerun()
            else:
                st.caption(f"Showing **Version {active_rm['version']}** ({active_rm['duration_days']}-Day Roadmap • Created {active_rm['created_at']})")

            roadmap.render_roadmap_ui(active_rm["roadmap_json"], username, selected_career, roadmap_id=active_rm["id"])

            with st.expander("🔄 Generate a New Roadmap Version (Preserves Current Version)"):
                st.caption("Generating a new version archives your current roadmap so past plans and task histories are never lost.")
                new_dur = st.selectbox("New Duration", [30, 60, 90], format_func=lambda x: f"{x}-Day Roadmap", index=1, key=f"rm_new_dur_{username}")
                new_hrs = st.number_input("Weekly Study Hours (Optional)", min_value=1, max_value=60, value=int(weekly_hours) if weekly_hours else 10, key=f"rm_new_hrs_{username}")
                style_choices = ["Hands-on Projects", "Balanced (Theory + Practice)", "Theory & Reading First", "Video & Guided Courses"]
                cur_ls_idx = style_choices.index(learning_style) if learning_style in style_choices else 1
                new_style = st.selectbox("Learning Preference", style_choices, index=cur_ls_idx, key=f"rm_new_style_{username}")
                confirm_regen = st.checkbox(
                    "Confirm creating a new roadmap version (current version will remain saved in history)",
                    key=f"confirm_regen_{username}_{selected_career}",
                )
                if st.button("✨ Create New Roadmap Version", disabled=not confirm_regen, key=f"rm_regen_btn_{username}"):
                    with st.spinner("Constructing new personalized curriculum version..."):
                        sel_match = next((x for x in matches if x["career_name"] == selected_career), None)
                        if sel_match:
                            gap = sel_match["skills_gap"]
                            real_match_pct = sel_match["match_percentage"]
                        else:
                            calc = recommendation.calculate_intelligent_recommendations(logic, creativity, communication, user_skills, preferences)
                            sel_match = next(x for x in calc if x["career_name"] == selected_career)
                            gap = sel_match["skills_gap"]
                            real_match_pct = sel_match["match_percentage"]
                        ai_rm = roadmap.generate_custom_roadmap(
                            selected_career, gap["already_have"], gap["need_to_learn"],
                            duration_days=new_dur, weekly_hours=new_hrs, learning_style=new_style
                        )
                        rec_courses = utils.get_recommended_courses_for_career(selected_career)
                        courses_text = "\n".join([f"[{c['platform']}] {c['title']} - {c['link']}" for c in rec_courses])
                        database.create_versioned_roadmap(
                            username, selected_career, new_dur, new_hrs, new_style,
                            ai_rm, courses_text, match_percentage=real_match_pct, skills_gap=gap
                        )
                        if roadmap.parse_roadmap_data(ai_rm).get("source") == "offline_fallback":
                            st.warning("AI service is currently unreachable — created an offline skill-gap curriculum tailored to your missing skills.")
                        else:
                            st.success("New roadmap version created!")
                        st.rerun()
        else:
            st.info(f"No roadmap has been generated for **{selected_career}** yet. Configure your preferences below and click Generate when ready.")
            with st.container(border=True):
                duration = st.selectbox("Roadmap Duration", [30, 60, 90], format_func=lambda x: f"{x}-Day Roadmap", index=1, key=f"rm_dur_{username}")
                col_rm1, col_rm2 = st.columns(2)
                with col_rm1:
                    rm_hrs = st.number_input("Weekly Study Hours", min_value=1, max_value=60, value=int(weekly_hours) if weekly_hours else 10, key=f"rm_hrs_{username}")
                with col_rm2:
                    style_choices = ["Hands-on Projects", "Balanced (Theory + Practice)", "Theory & Reading First", "Video & Guided Courses"]
                    cur_ls_idx = style_choices.index(learning_style) if learning_style in style_choices else 1
                    rm_style = st.selectbox("Learning Preference", style_choices, index=cur_ls_idx, key=f"rm_style_{username}")

                if st.button("✨ Generate My Personalized Roadmap", type="primary", use_container_width=True, key=f"rm_gen_btn_{username}"):
                    with st.spinner("AI is constructing your personalized curriculum..."):
                        sel_match = next((x for x in matches if x["career_name"] == selected_career), None)
                        if sel_match:
                            gap = sel_match["skills_gap"]
                            real_match_pct = sel_match["match_percentage"]
                        else:
                            calc = recommendation.calculate_intelligent_recommendations(logic, creativity, communication, user_skills, preferences)
                            sel_match = next(x for x in calc if x["career_name"] == selected_career)
                            gap = sel_match["skills_gap"]
                            real_match_pct = sel_match["match_percentage"]
                        ai_rm = roadmap.generate_custom_roadmap(
                            selected_career, gap["already_have"], gap["need_to_learn"],
                            duration_days=duration, weekly_hours=rm_hrs, learning_style=rm_style
                        )
                        rec_courses = utils.get_recommended_courses_for_career(selected_career)
                        courses_text = "\n".join([f"[{c['platform']}] {c['title']} - {c['link']}" for c in rec_courses])
                        database.create_versioned_roadmap(
                            username, selected_career, duration, rm_hrs, rm_style,
                            ai_rm, courses_text, match_percentage=real_match_pct, skills_gap=gap
                        )
                        if roadmap.parse_roadmap_data(ai_rm).get("source") == "offline_fallback":
                            st.warning("AI service is currently unreachable — created an offline skill-gap curriculum tailored to your missing skills.")
                        else:
                            st.success("Personalized roadmap created!")
                        st.rerun()

# =========================================================
# PAGE 6: 📄 RESUME ANALYZER
# =========================================================
elif page == "📄 Resume Analyzer":
    st.subheader("📄 ATS Resume Scanner & Auditor")
    career_keys_ra = list(recommendation.career_engine.CAREERS_DB.keys())
    ra_default_idx = career_keys_ra.index(target_career_name) if (target_career_name and target_career_name in career_keys_ra) else 0
    if not is_pinned:
        st.caption("Tip: Pin a Target Career in Assessment/Discovery so Resume Audits automatically align with your goal.")
    target_role = st.selectbox("Target Career Track", career_keys_ra, index=ra_default_idx, key=f"ra_role_{username}")
    uploaded_file = st.file_uploader("Upload Resume (PDF)", type=["pdf"], key=f"ra_upload_{username}")

    if uploaded_file is not None:
        if st.button("Analyze Resume ATS Score", type="primary", key=f"ra_run_{username}"):
            with st.spinner("Scanning resume against ATS rules..."):
                extracted_txt = utils.extract_text_from_pdf(uploaded_file)
                if "Error" in extracted_txt or not extracted_txt.strip():
                    st.error("Error: Could not extract text from the resume. Please ensure it is a valid, uncorrupted PDF file.")
                else:
                    uploaded_file.seek(0)
                    feedback = resume_analyzer.analyze_resume_ats(target_role, uploaded_file)
                    if feedback.startswith("Error:"):
                        st.error(feedback)
                    else:
                        score_val = resume_analyzer.parse_ats_score(feedback)
                        database.save_uploaded_resume_meta(
                            username,
                            target_role,
                            uploaded_file.name,
                            getattr(uploaded_file, "size", 0),
                            len(extracted_txt),
                        )
                        database.save_resume_audit(username, target_role, score_val, feedback)
                        st.success("ATS audit saved to your account!")
                        st.rerun()

    # Load persisted audit & upload metadata strictly for this user
    persisted_audit = database.get_latest_resume_audit(username, target_career=target_role)
    uploaded_meta = database.get_uploaded_resumes(username, target_career=target_role)

    if persisted_audit:
        saved_feedback = persisted_audit["feedback"]
        saved_score = persisted_audit["score"]
        audit_role = persisted_audit["target_career"]
        if saved_score is not None:
            score_display = f"{int(round(saved_score))}/100"
            score_color = "#34D399" if saved_score >= 75 else "#FBBF24" if saved_score >= 50 else "#F87171"
        else:
            score_display = "Score Unavailable"
            score_color = "#94A3B8"
        st.markdown(f"""
        <div class='glass-card' style='margin: 16px 0;'>
            <div style='display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap;'>
                <div>
                    <h3 style='margin: 0; color: #F8FAFC;'>ATS Audit Report</h3>
                    <p style='margin: 2px 0 0 0; font-size: 0.88rem; color: #94A3B8;'>Target Track: <b>{audit_role}</b> &bull; Audited: {persisted_audit['timestamp']}</p>
                </div>
                <div style='text-align: right;'>
                    <div style='font-size: 2rem; font-weight: 800; color: {score_color}; line-height: 1;'>{score_display}</div>
                    <div style='font-size: 0.78rem; color: #CBD5E1; text-transform: uppercase; font-weight: 600;'>Compatibility Score</div>
                </div>
            </div>
        </div>
        """, unsafe_allow_html=True)
        st.markdown(saved_feedback)
    else:
        st.info(f"No ATS audit recorded for **{target_role}** yet. Upload a PDF resume and click **Analyze Resume ATS Score** when ready.")

    if uploaded_meta:
        with st.expander(f"📁 Your Uploaded Resume History for {target_role} ({len(uploaded_meta)})"):
            for um in uploaded_meta[:5]:
                st.markdown(f"- **{um['file_name']}** ({um['file_size']} bytes, {um['char_count']} chars extracted) — *{um['uploaded_at']}*")

# =========================================================
# PAGE 7: 🎤 MOCK INTERVIEW
# =========================================================
elif page == "🎤 Mock Interview":
    st.subheader("🎤 AI Mock Interview Room")
    mock_state = st.session_state.mock_interview

    if not mock_state["active"]:
        career_keys_mi = list(recommendation.career_engine.CAREERS_DB.keys())
        mi_default_idx = career_keys_mi.index(target_career_name) if (target_career_name and target_career_name in career_keys_mi) else 0
        target_role = st.selectbox("Target Role", career_keys_mi, index=mi_default_idx, key=f"mi_role_{username}")
        persona = st.selectbox(
            "Interviewer Style",
            ["Standard Recruiter", "Strict Tech Lead", "Friendly HR Recruiter", "Fast-Paced Startup Founder"],
            key=f"mi_persona_{username}",
        )

        if st.button("Start Mock Interview", type="primary", key=f"mi_start_{username}"):
            first_q = f"Hello! Welcome to your interview for {target_role}. Could you introduce yourself and explain why you're interested in this role?"
            st.session_state.mock_interview = {
                "active": True,
                "career_name": target_role,
                "persona": persona,
                "history": [{"type": "question", "text": first_q}],
                "current_question": first_q,
                "question_count": 1,
                "evaluation": ""
            }
            speak_ai(first_q)
            st.rerun()

        past_interviews = database.get_mock_interview_history(username, career_name=target_role)
        if mock_state.get("evaluation"):
            st.markdown("### 📝 Latest Interview Evaluation")
            st.markdown(mock_state["evaluation"])
        elif past_interviews:
            latest_mi = past_interviews[0]
            score_txt = f"{round(float(latest_mi['score']), 1)}/100" if latest_mi.get("score") is not None else "Score Unavailable"
            st.markdown(f"### 📝 Last Saved Interview for {target_role} ({score_txt})")
            st.caption(f"Persona: {latest_mi.get('persona') or 'Standard'} • Recorded: {latest_mi['timestamp']}")
            st.markdown(latest_mi["feedback"])
        else:
            st.info(f"No mock interviews completed for **{target_role}** yet. Click **Start Mock Interview** when you're ready to practice.")
    else:
        st.write(f"**Interviewing For:** `{mock_state['career_name']}` ({mock_state.get('persona', 'Standard Recruiter')}) | Question {mock_state['question_count']} of 5")
        st.markdown(f"<div class='glass-card'><p style='color:#A78BFA; font-weight:700;'>Interviewer:</p><p>{mock_state['current_question']}</p></div>", unsafe_allow_html=True)
        speak_ai(mock_state['current_question'])

        user_ans = st.text_area("Your Response:", key=f"mi_ans_{username}_{mock_state['question_count']}")
        col_mi1, col_mi2 = st.columns([2, 1])
        with col_mi1:
            if st.button("Submit Answer", type="primary", use_container_width=True, key=f"mi_submit_{username}"):
                if user_ans.strip():
                    st.session_state.mock_interview["history"].append({"type": "answer", "text": user_ans})
                    if mock_state["question_count"] < 5:
                        next_q = interview.get_next_question(mock_state["career_name"], st.session_state.mock_interview["history"], mock_state["persona"])
                        st.session_state.mock_interview["history"].append({"type": "question", "text": next_q})
                        st.session_state.mock_interview["question_count"] += 1
                        st.session_state.mock_interview["current_question"] = next_q
                        st.rerun()
                    else:
                        scorecard = interview.evaluate_interview_performance(mock_state["career_name"], st.session_state.mock_interview["history"])
                        if scorecard.startswith("⚠️"):
                            st.error(scorecard)
                        else:
                            parsed_score = interview.parse_interview_score(scorecard)
                            database.save_mock_interview(
                                username,
                                mock_state["career_name"],
                                scorecard,
                                parsed_score,
                                persona=mock_state.get("persona", ""),
                                transcript=st.session_state.mock_interview["history"],
                            )
                            st.session_state.mock_interview["active"] = False
                            st.session_state.mock_interview["evaluation"] = scorecard
                            if parsed_score is not None:
                                st.success(f"Interview complete! Saved Overall Score: {parsed_score}/100")
                            else:
                                st.warning("Interview complete! Evaluation saved, though a numeric score could not be parsed.")
                            st.markdown(scorecard)
                else:
                    st.warning("Please enter an answer before submitting.")
        with col_mi2:
            if st.button("Cancel Session", use_container_width=True, key=f"mi_cancel_{username}"):
                st.session_state.mock_interview = {
                    "active": False,
                    "career_name": "",
                    "persona": "Standard Recruiter",
                    "history": [],
                    "current_question": "",
                    "question_count": 0,
                    "evaluation": ""
                }
                st.rerun()

# =========================================================
# PAGE 8: ⚖️ CAREER COMPARISON
# =========================================================
elif page == "⚖️ Career Comparison":
    st.subheader("⚖️ Head-to-Head Role Showdown")
    all_comp_roles = list(recommendation.career_engine.CAREERS_DB.keys())
    role_a_default = all_comp_roles.index(target_career_name) if (target_career_name and target_career_name in all_comp_roles) else 0
    role_b_default = 1 if role_a_default != 1 else 0

    col1, col2 = st.columns(2)
    with col1:
        role_a = st.selectbox("Select Role A", all_comp_roles, index=role_a_default, key=f"comp_a_{username}")
        meta_a = recommendation.career_engine.CAREERS_DB[role_a]
    with col2:
        role_b = st.selectbox("Select Role B", all_comp_roles, index=role_b_default, key=f"comp_b_{username}")
        meta_b = recommendation.career_engine.CAREERS_DB[role_b]

    if st.button("💾 Save Comparison to My Account", key=f"comp_save_{username}"):
        database.save_career_comparison(username, role_a, role_b)
        st.success(f"Saved comparison: {role_a} vs {role_b}")

    col_m1, col_m2 = st.columns(2)
    with col_m1:
        st.markdown(f"""
        <div class='glass-card' style='border-top: 3px solid #8B5CF6;'>
            <h3 style='margin: 0 0 10px 0; color: #A78BFA;'>{role_a}</h3>
            <p style='margin: 4px 0;'>💰 <b>Salary Range:</b> <span style='color: #34D399;'>{meta_a['salary']}</span></p>
            <p style='margin: 4px 0;'>📈 <b>Market Growth:</b> {meta_a['growth']}</p>
            <p style='margin: 4px 0;'>🔥 <b>Industry Demand:</b> {meta_a['demand']}</p>
            <p style='margin: 4px 0;'>🏢 <b>Typical Work Style:</b> {meta_a.get('work_style', 'Flexible')}</p>
        </div>
        """, unsafe_allow_html=True)
    with col_m2:
        st.markdown(f"""
        <div class='glass-card' style='border-top: 3px solid #3B82F6;'>
            <h3 style='margin: 0 0 10px 0; color: #60A5FA;'>{role_b}</h3>
            <p style='margin: 4px 0;'>💰 <b>Salary Range:</b> <span style='color: #34D399;'>{meta_b['salary']}</span></p>
            <p style='margin: 4px 0;'>📈 <b>Market Growth:</b> {meta_b['growth']}</p>
            <p style='margin: 4px 0;'>🔥 <b>Industry Demand:</b> {meta_b['demand']}</p>
            <p style='margin: 4px 0;'>🏢 <b>Typical Work Style:</b> {meta_b.get('work_style', 'Flexible')}</p>
        </div>
        """, unsafe_allow_html=True)

    st.markdown("### 📊 Trait Alignment Comparison")
    user_traits_for_comp = (
        {"logic": logic, "creativity": creativity, "communication": communication}
        if (logic is not None and creativity is not None and communication is not None)
        else None
    )
    comp_fig = dashboard.generate_comparison_radar(
        role_a, meta_a["ideal_traits"],
        role_b, meta_b["ideal_traits"],
        user_traits_for_comp,
    )
    st.plotly_chart(comp_fig, use_container_width=True)

    st.markdown("### 🧩 Skills Breakdown & Overlap")
    skills_a = set(meta_a.get("required_skills", []))
    skills_b = set(meta_b.get("required_skills", []))
    shared_skills = skills_a.intersection(skills_b)
    unique_a = skills_a - skills_b
    unique_b = skills_b - skills_a

    c_v1, c_v2, c_v3 = st.columns(3)
    with c_v1:
        st.markdown(f"<div class='glass-card'><h4 style='color: #A78BFA; margin-top:0;'>Unique to {role_a}</h4>", unsafe_allow_html=True)
        for s in unique_a:
            st.markdown(f"<span class='badge-need'>{s}</span>", unsafe_allow_html=True)
        st.markdown("</div>", unsafe_allow_html=True)
    with c_v2:
        st.markdown("<div class='glass-card'><h4 style='color: #34D399; margin-top:0;'>🤝 Shared Skills</h4>", unsafe_allow_html=True)
        for s in shared_skills:
            st.markdown(f"<span class='badge-have'>{s}</span>", unsafe_allow_html=True)
        if not shared_skills:
            st.markdown("<p style='color:#94A3B8; font-size:0.85rem;'>No direct skill overlap.</p>", unsafe_allow_html=True)
        st.markdown("</div>", unsafe_allow_html=True)
    with c_v3:
        st.markdown(f"<div class='glass-card'><h4 style='color: #60A5FA; margin-top:0;'>Unique to {role_b}</h4>", unsafe_allow_html=True)
        for s in unique_b:
            st.markdown(f"<span class='badge-need' style='border-color: rgba(59, 130, 246, 0.4); color: #93C5FD;'>{s}</span>", unsafe_allow_html=True)
        st.markdown("</div>", unsafe_allow_html=True)

    saved_comps = database.get_career_comparisons(username)
    if saved_comps:
        with st.expander(f"🕘 Your Recent Saved Comparisons ({len(saved_comps)})"):
            for sc in saved_comps:
                st.markdown(f"- **{sc['role_a']}** vs **{sc['role_b']}** (*{sc['created_at']}*)")

# =========================================================
# PAGE 9: 🏛️ GOVT & COMPETITIVE EXAMS
# =========================================================
elif page == "🏛️ Govt & Competitive Exams":
    st.subheader("🏛️ Government & Competitive Exams Hub")
    st.markdown("Comprehensive blueprints, 12-month phased roadmaps, syllabus breakdowns, and AI answer evaluations for Civil Services, SSC, Banking, Teaching, Defense, and CA aspirants.")

    exam_list = govt_exams.get_all_exams()
    default_exam_idx = 0
    if target_career_name:
        for idx, ek in enumerate(exam_list):
            if any(tok in ek.lower() for tok in target_career_name.lower().split() if len(tok) > 2):
                default_exam_idx = idx
                break

    selected_exam_key = st.selectbox(
        "🎯 Select Target Examination Track:",
        exam_list,
        index=default_exam_idx,
        key=f"govt_exam_sel_{username}",
    )
    exam = govt_exams.get_exam_details(selected_exam_key)

    if exam:
        st.markdown(f"""
<div class='glass-card' style='border-left: 4px solid #8B5CF6; margin-bottom: 20px;'>
<div style='display: flex; justify-content: space-between; align-items: flex-start; flex-wrap: wrap; gap: 10px;'>
<div>
<h3 style='color: #F8FAFC; margin: 0 0 6px 0;'>{selected_exam_key}</h3>
<div style='color: #A78BFA; font-weight: 600; font-size: 0.9rem;'>Conducting Body: {exam['authority']}</div>
</div>
<div>
<a href='{exam['official_url']}' target='_blank' style='text-decoration: none;'>
<button style='background: linear-gradient(135deg, #8B5CF6, #10B981); color: white; border: none; border-radius: 8px; padding: 8px 16px; font-weight: 700; font-size: 0.85rem; cursor: pointer; box-shadow: 0 4px 12px rgba(139, 92, 246, 0.3);'>Official Portal ↗</button>
</a>
</div>
</div>
<p style='color: #CBD5E1; font-size: 0.9rem; margin: 12px 0; line-height: 1.5;'>{exam['overview']}</p>
<div style='display: flex; gap: 10px; flex-wrap: wrap; margin-top: 10px;'>
<span style='background: rgba(16, 185, 129, 0.15); color: #34D399; padding: 4px 12px; border-radius: 12px; font-size: 0.85rem; font-weight: 700;'>💰 {exam['salary_range']}</span>
<span style='background: rgba(255, 255, 255, 0.05); color: #CBD5E1; padding: 4px 12px; border-radius: 12px; font-size: 0.85rem;'>🎓 {exam['eligibility']}</span>
<span style='background: rgba(255, 255, 255, 0.05); color: #CBD5E1; padding: 4px 12px; border-radius: 12px; font-size: 0.85rem;'>⏳ Age: {exam['age_limit']}</span>
<span style='background: rgba(255, 255, 255, 0.05); color: #CBD5E1; padding: 4px 12px; border-radius: 12px; font-size: 0.85rem;'>🔄 Attempts: {exam['attempts']}</span>
</div>
</div>
""", unsafe_allow_html=True)

        tab_blueprint, tab_roadmap, tab_ai_eval, tab_portals = st.tabs([
            "📋 Stages & Syllabus",
            "🗺️ 12-Month Preparation Roadmap",
            "✍️ AI Answer Writing & Evaluator",
            "🌐 Official Portals & Resources"
        ])

        with tab_blueprint:
            st.markdown("#### 🎯 Examination Stages & Architecture")
            col_stages = st.columns(len(exam['stages']))
            for idx, stage in enumerate(exam['stages']):
                with col_stages[idx]:
                    st.markdown(f"""
<div class='glass-card' style='height: 100%;'>
<div style='font-weight: 700; color: #A78BFA; font-size: 0.95rem; margin-bottom: 8px;'>{stage['stage']}</div>
<p style='color: #CBD5E1; font-size: 0.85rem; line-height: 1.5; margin: 0;'>{stage['details']}</p>
</div>
""", unsafe_allow_html=True)

            st.markdown("<h4 style='margin-top: 24px;'>📚 Core Syllabus Breakdown</h4>", unsafe_allow_html=True)
            cols_s = st.columns(2)
            for idx, item in enumerate(exam['syllabus_highlights']):
                with cols_s[idx % 2]:
                    st.markdown(f"""
<div style='background: rgba(255, 255, 255, 0.03); border: 1px solid rgba(255, 255, 255, 0.08); border-radius: 10px; padding: 10px 14px; margin-bottom: 8px; color: #F8FAFC; font-size: 0.9rem;'>
📌 {item}
</div>
""", unsafe_allow_html=True)

        with tab_roadmap:
            st.markdown("#### 🗺️ Strategic 12-Month Phased Roadmap")
            st.markdown("Your preparation checkmarks are saved strictly to your account:")

            saved_govt_goals = set(database.get_govt_exam_progress(username, selected_exam_key))
            for p_idx, phase in enumerate(exam['roadmap_phases']):
                with st.expander(f"📍 {phase['phase']}", expanded=(p_idx == 0)):
                    for g_idx, goal in enumerate(phase['goals']):
                        goal_id = f"p{p_idx}_g{g_idx}"
                        was_done = goal_id in saved_govt_goals
                        checked = st.checkbox(
                            goal,
                            value=was_done,
                            key=f"govt_goal_{username}_{selected_exam_key}_{p_idx}_{g_idx}",
                        )
                        if checked != was_done:
                            if checked:
                                saved_govt_goals.add(goal_id)
                            else:
                                saved_govt_goals.discard(goal_id)
                            database.save_govt_exam_progress(username, selected_exam_key, list(saved_govt_goals))
                            st.rerun()

        with tab_ai_eval:
            st.markdown("#### ✍️ AI Subjective Answer & Essay Evaluator")
            st.markdown("Practice real exam-standard questions and receive instant constructive evaluation on **structure, content accuracy, missing dimensions, and scoring** out of 10.")

            q_options = [q["question"] for q in exam['sample_questions']] + ["✍️ Custom Question (Write your own)"]
            selected_q = st.selectbox("Select a Practice Question or Enter Your Own:", q_options, key=f"govt_q_{username}")

            if selected_q == "✍️ Custom Question (Write your own)":
                question_text = st.text_input("Enter Question Title / Topic:", placeholder="e.g. Discuss the separation of powers under the Indian Constitution...", key=f"govt_custom_q_{username}")
            else:
                question_text = selected_q

            aspirant_answer = st.text_area(
                "Write or Paste Your Answer Below (Recommended: 150 - 250 words):",
                height=180,
                placeholder="Start typing your structured answer here (Introduction, Core Body Points, Conclusion)...",
                key=f"govt_ans_{username}",
            )

            if st.button("✨ Evaluate My Answer with AI", type="primary", use_container_width=True, key=f"govt_eval_btn_{username}"):
                if not aspirant_answer.strip():
                    st.warning("⚠️ Please enter your answer text before submitting for evaluation.")
                else:
                    with st.spinner("Analyzing answer structure, factual accuracy, and scoring against exam benchmarks..."):
                        evaluation_feedback = govt_exams.evaluate_aspirant_answer(
                            selected_exam_key, question_text, aspirant_answer
                        )
                        st.markdown(f"""
<div class='glass-card' style='border-color: rgba(139, 92, 246, 0.4); margin-top: 16px;'>
<h3 style='color: #A78BFA; margin-top: 0;'>📝 AI Evaluation Report</h3>
{evaluation_feedback}
</div>
""", unsafe_allow_html=True)

        with tab_portals:
            st.markdown("#### 🌐 Official Examination Authorities & Direct Portals")
            p_col1, p_col2, p_col3 = st.columns(3)
            portals = [
                {"name": "UPSC Official Portal", "desc": "Civil Services, NDA, CDS notifications & syllabus", "url": "https://upsc.gov.in"},
                {"name": "SSC Official Portal", "desc": "CGL, CHSL, CPO notifications & calendar", "url": "https://ssc.gov.in"},
                {"name": "IBPS Portal", "desc": "Bank PO, Clerk & Specialist Officer examinations", "url": "https://www.ibps.in"},
                {"name": "RBI Opportunities", "desc": "Reserve Bank of India Grade B Managerial recruitments", "url": "https://opportunities.rbi.org.in"},
                {"name": "NTA UGC NET", "desc": "National Eligibility Test for Assistant Professor & JRF", "url": "https://ugcnet.nta.ac.in"},
                {"name": "ICAI Portal", "desc": "Chartered Accountancy exam dates, RTPs & announcements", "url": "https://www.icai.org"}
            ]
            for idx, p in enumerate(portals):
                c = [p_col1, p_col2, p_col3][idx % 3]
                with c:
                    st.markdown(f"""
<div class='glass-card' style='margin-bottom: 12px;'>
<div style='font-weight: 700; color: #F8FAFC; font-size: 0.95rem; margin-bottom: 4px;'>{p['name']}</div>
<p style='color: #94A3B8; font-size: 0.8rem; margin-bottom: 12px; line-height: 1.3;'>{p['desc']}</p>
<a href='{p['url']}' target='_blank' style='text-decoration: none;'>
<button style='background: rgba(255, 255, 255, 0.08); color: #CBD5E1; border: 1px solid rgba(255, 255, 255, 0.15); border-radius: 6px; padding: 6px 12px; font-size: 0.8rem; font-weight: 600; cursor: pointer;'>Visit Official Site ↗</button>
</a>
</div>
""", unsafe_allow_html=True)

# =========================================================
# PAGE 10: 💼 JOBS & INTERNSHIPS
# =========================================================
elif page in ["💼 Jobs & Internships", "💼 Job Recommendations"]:
    st.subheader("💼 Jobs, External Portals & Application Tracker")
    career_keys_j = list(recommendation.career_engine.CAREERS_DB.keys())
    j_default_idx = career_keys_j.index(target_career_name) if (target_career_name and target_career_name in career_keys_j) else 0
    selected_role = st.selectbox("Target Career Track", career_keys_j, index=j_default_idx, key=f"jobs_role_{username}")

    internshala_categories = {
        "AI Engineer": "artificial-intelligence-ai",
        "Machine Learning Engineer": "machine-learning",
        "Data Scientist": "data-science",
        "Data Analyst": "data-analytics",
        "Frontend Developer": "front-end-development",
        "Backend Developer": "backend-development",
        "Full Stack Developer": "full-stack-development",
        "Cybersecurity Engineer": "cyber-security",
        "Ethical Hacker": "ethical-hacking",
        "Cloud Engineer": "cloud-computing",
        "DevOps Engineer": "devops",
        "Software Engineer": "software-development",
        "Mobile App Developer": "mobile-app-development",
        "UI UX Designer": "ui-ux-design",
        "Blockchain Developer": "blockchain",
        "Game Developer": "game-development",
        "Embedded Engineer": "embedded-systems",
        "QA Engineer": "quality-assurance",
        "Database Administrator": "database-administration",
        "Business Analyst": "business-analytics",
        "Product Manager": "product-management"
    }

    tab_portals_j, tab_tracker_j, tab_explore_j = st.tabs([
        "🌐 External Job Portals",
        "📋 My Application Tracker",
        "💡 AI Role Exploration (Sample Ideas)",
    ])

    with tab_portals_j:
        st.markdown(f"Direct external job and internship searches tailored to **{selected_role}**" + (f" and your skills (`{user_skills}`)" if user_skills else "") + ":")
        encoded_role = urllib.parse.quote_plus(selected_role)
        if selected_role in internshala_categories:
            internshala_url = f"https://internshala.com/internships/{internshala_categories[selected_role]}-internship/"
        else:
            clean_slug = re.sub(r'[^a-zA-Z0-9]+', '-', selected_role).strip('-').lower()
            internshala_url = f"https://internshala.com/internships/keywords-{clean_slug}/"

        p1, p2, p3, p4 = st.columns(4)
        ext_links = [
            ("Internshala", "Internships & entry roles", internshala_url, "#1295D8"),
            ("Unstop", "Internships & competitions", f"https://unstop.com/internships?search={encoded_role}", "#1C4980"),
            ("LinkedIn", "Jobs & internships", f"https://www.linkedin.com/jobs/search/?keywords={encoded_role}", "#0A66C2"),
            ("Indeed", "Full-time & junior openings", f"https://www.indeed.com/jobs?q={encoded_role}", "#2164f3"),
        ]
        for col_p, (pname, pdesc, purl, pcol) in zip([p1, p2, p3, p4], ext_links):
            with col_p:
                st.markdown(f"""
                <div class='glass-card' style='text-align:center;'>
                    <div style='font-weight:700; color:#F8FAFC; font-size:1rem;'>{pname}</div>
                    <div style='font-size:0.78rem; color:#94A3B8; margin:4px 0 12px 0;'>{pdesc}</div>
                    <a href='{purl}' target='_blank' style='text-decoration:none;'>
                        <button style='background:{pcol}; color:white; border:none; border-radius:8px; padding:8px 14px; font-weight:700; font-size:0.8rem; cursor:pointer; width:100%;'>Open {pname} ↗</button>
                    </a>
                </div>
                """, unsafe_allow_html=True)
        st.caption("External portals open outside CareerPath AI. Log any real applications you submit in the **My Application Tracker** tab.")

    with tab_tracker_j:
        st.markdown("Track your real applications and interview stages. Only applications you add yourself are stored here.")
        with st.expander("➕ Log a New Job / Internship Application", expanded=False):
            col_a1, col_a2 = st.columns(2)
            with col_a1:
                app_company = st.text_input("Company / Organization", key=f"ja_comp_{username}")
                app_platform = st.selectbox("Source Platform", ["LinkedIn", "Internshala", "Unstop", "Indeed", "Company Career Page", "Referral", "Other"], key=f"ja_plat_{username}")
            with col_a2:
                app_title = st.text_input("Role Title", value=selected_role, key=f"ja_title_{username}")
                app_status = st.selectbox("Current Status", ["Saved", "Applied", "Interviewing", "Offer", "Rejected"], key=f"ja_status_{username}")
            app_url = st.text_input("Posting URL (Optional)", key=f"ja_url_{username}")
            app_notes = st.text_area("Notes (Optional)", key=f"ja_notes_{username}")

            if st.button("💾 Save Application Record", type="primary", key=f"ja_save_{username}"):
                if not app_company.strip() or not app_title.strip():
                    st.warning("Please enter both Company and Role Title.")
                else:
                    database.save_job_application(
                        username, selected_role, app_company.strip(), app_title.strip(),
                        app_platform, app_url.strip(), app_status, app_notes.strip()
                    )
                    st.success("Application saved to your tracker!")
                    st.rerun()

        my_apps = database.get_job_applications(username)
        if my_apps:
            status_choices = ["Saved", "Applied", "Interviewing", "Offer", "Rejected"]
            for ap in my_apps:
                with st.container(border=True):
                    c_ap1, c_ap2, c_ap3 = st.columns([2.2, 1.2, 0.8], vertical_alignment="center")
                    with c_ap1:
                        st.markdown(f"**{ap['role_title']}** at **{ap['company']}** (`{ap['career_name']}`)")
                        st.caption(f"Platform: {ap['platform']} • Updated: {ap['updated_at']}" + (f" • Notes: {ap['notes']}" if ap['notes'] else ""))
                        if ap["job_url"]:
                            st.markdown(f"[Open Posting ↗]({ap['job_url']})")
                    with c_ap2:
                        new_st = st.selectbox(
                            "Status",
                            status_choices,
                            index=status_choices.index(ap["status"]) if ap["status"] in status_choices else 0,
                            key=f"ja_upd_sel_{username}_{ap['id']}",
                            label_visibility="collapsed",
                        )
                        if new_st != ap["status"]:
                            database.update_job_application_status(username, ap["id"], new_st)
                            st.rerun()
                    with c_ap3:
                        if st.button("🗑️ Delete", key=f"ja_del_{username}_{ap['id']}", use_container_width=True):
                            database.delete_job_application(username, ap["id"])
                            st.rerun()
        else:
            st.info("You haven't logged any job or internship applications yet. Click **Log a New Job / Internship Application** above whenever you save or apply for a real opening.")

    with tab_explore_j:
        st.warning("⚠️ The profiles below are **AI-generated sample role ideas** for exploration and resume alignment—not live verified job openings.")
        col_jf1, col_jf2 = st.columns(2)
        with col_jf1:
            opp_filter = st.selectbox("Opportunity Type", ["All Opportunities", "🎓 Internships", "💼 Full-Time Roles"], key=f"je_opp_{username}")
        with col_jf2:
            mode_filter = st.selectbox("Workplace Mode", ["All Modes", "Remote / Work from Home", "Hybrid", "Onsite"], key=f"je_mode_{username}")

        jobs_key = f"jobs_{username}_{selected_role}"
        if st.button("✨ Generate Sample Role Profiles (AI)", use_container_width=True, key=f"je_btn_{username}"):
            with st.spinner(f"Generating sample role profiles for {selected_role}..."):
                st.session_state[jobs_key] = utils.fetch_ai_job_listings(selected_role)

        jobs_list = st.session_state.get(jobs_key, [])
        if jobs_list:
            filtered_jobs = []
            for j in jobs_list:
                j_type = j.get('type', 'Full-time')
                j_loc = j.get('location', '').lower()
                if opp_filter == "🎓 Internships" and j_type != "Internship":
                    continue
                if opp_filter == "💼 Full-Time Roles" and j_type != "Full-time":
                    continue
                if mode_filter == "Remote / Work from Home" and "remote" not in j_loc and "work from home" not in j_loc:
                    continue
                if mode_filter == "Hybrid" and "hybrid" not in j_loc:
                    continue
                if mode_filter == "Onsite" and ("remote" in j_loc or "hybrid" in j_loc):
                    continue
                filtered_jobs.append(j)

            for job in filtered_jobs:
                skills_chips = "".join([f"<span class='badge-have' style='font-size:0.75rem;'>{sk}</span>" for sk in job.get('skills', [])])
                comp_value = str(job.get('compensation', job.get('salary', 'N/A'))).replace('$', '₹')
                st.markdown(f"""
<div class='glass-card' style='border-left: 4px solid #8B5CF6; margin-bottom: 12px;'>
    <div style='display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap;'>
        <h4 style='color:#F8FAFC; margin:0;'>{job['title']} (Sample Profile)</h4>
        <span style='color:#34D399; font-weight:700; font-size:0.85rem;'>{comp_value}</span>
    </div>
    <div style='font-size:0.84rem; color:#CBD5E1; margin:4px 0;'>📍 {job['location']} &bull; ⏱️ {job.get('duration', 'N/A')}</div>
    <p style='color:#94A3B8; font-size:0.88rem; margin:8px 0;'>{job['description']}</p>
    <div>{skills_chips}</div>
</div>
""", unsafe_allow_html=True)

# =========================================================
# PAGE 11: 👤 PROFILE & SETTINGS
# =========================================================
elif page == "👤 Profile & Settings":
    st.subheader("👤 User Profile & Portfolio Dossier")

    user_gam = database.get_user_gamification(username)
    xp = user_gam.get("xp", 0)
    level = (xp // 100) + 1

    tier_badge = "<span style='background: rgba(16, 185, 129, 0.2); color: #34D399; padding: 4px 14px; border-radius: 20px; font-weight: 700; font-size: 0.85rem; border: 1px solid rgba(16, 185, 129, 0.4); margin-right: 8px;'>⚡ Pro Member</span>" if is_pro else "<span style='background: rgba(255, 255, 255, 0.06); color: #94A3B8; padding: 4px 14px; border-radius: 20px; font-weight: 700; font-size: 0.85rem; border: 1px solid rgba(255, 255, 255, 0.12); margin-right: 8px;'>🌱 Free Member</span>"
    traits_display = (
        f"Logic: <b>{logic}/10</b> | Creativity: <b>{creativity}/10</b> | Communication: <b>{communication}/10</b>"
        if (logic is not None and creativity is not None and communication is not None)
        else "Not assessed yet"
    )

    st.markdown(f"""
<div class='glass-card'>
    <div style='display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap;'>
        <div>
            <h2 style='margin:0; color: #F8FAFC;'>{st.session_state.name}</h2>
            <span style='color: #A78BFA; font-weight: 600;'>@{username}</span>
        </div>
        <div style='text-align: right;'>
            {tier_badge}
            <span style='background: linear-gradient(135deg, #8B5CF6, #10B981); color: white; padding: 4px 14px; border-radius: 20px; font-weight: 700; font-size: 0.85rem;'>
                Level {level} Explorer &bull; {xp} XP
            </span>
        </div>
    </div>
    <hr style='border-color: rgba(255, 255, 255, 0.08); margin: 16px 0;'>
    <p>🎓 <b>Education:</b> {education_level if education_level else "Not specified"}</p>
    <p>🛠️ <b>Registered Core Skills:</b> {user_skills if user_skills else "None entered yet"}</p>
    <p>🧠 <b>Trait Calibration:</b> {traits_display}</p>
    <p>📌 <b>Target Career:</b> {target_career_name if is_pinned else "Not selected yet"}</p>
    <p>🎯 <b>Career Goals:</b> {career_goals if career_goals else "Not specified"}</p>
</div>
""", unsafe_allow_html=True)

    st.markdown("### 💎 Membership & Subscription")
    if is_pro:
        col_s1, col_s2 = st.columns([3, 1])
        with col_s1:
            st.markdown("""
<div class='glass-card' style='border-color: rgba(16, 185, 129, 0.35); background: rgba(16, 185, 129, 0.04);'>
    <h4 style='color: #34D399; margin-top: 0;'>⚡ Active Pro Subscription</h4>
    <p style='color: #CBD5E1; font-size: 0.9rem; margin-bottom: 6px;'><b>Status:</b> Active Pro Member &bull; <b>Plans:</b> 1 Month, 1 Year, 3 Years</p>
    <p style='color: #94A3B8; font-size: 0.85rem; margin: 0;'>Unlimited AI Career Guidance, Voice Interviews, 24-Week Interactive Roadmap, &amp; Priority Internship Applications unlocked.</p>
</div>
""", unsafe_allow_html=True)
        with col_s2:
            st.write("")
            st.write("")
            if st.button("Cancel Subscription", use_container_width=True, key=f"cancel_pro_{username}"):
                database.cancel_pro_subscription(username)
                st.session_state.is_pro = False
                st.warning("Subscription cancelled. Reverted to Free Member tier.")
                st.rerun()
    else:
        col_s1, col_s2 = st.columns([3, 1])
        with col_s1:
            st.markdown("""
<div class='glass-card'>
    <h4 style='color: #F8FAFC; margin-top: 0;'>🌱 Free Member Tier</h4>
    <p style='color: #CBD5E1; font-size: 0.9rem; margin-bottom: 6px;'><b>Status:</b> Free Plan &bull; Standard AI recommendations &amp; basic job search.</p>
    <p style='color: #94A3B8; font-size: 0.85rem; margin: 0;'>Choose from 1 Month (₹499), 1 Year (₹3,999), or 3 Years (₹7,999) to unlock advanced AI mock interviews, ATS resume scoring, and full roadmaps.</p>
</div>
""", unsafe_allow_html=True)
        with col_s2:
            st.write("")
            st.write("")
            if st.button("🚀 Upgrade to Pro", use_container_width=True, type="primary", key=f"up_pro_{username}"):
                show_subscription_modal()

    st.markdown("### 📥 Export Career Portfolio Dossier")
    if not top_match:
        st.info("Select and pin a Target Career in **🎯 Assessment → Career Discovery** to generate your target-specific Career Portfolio Dossier PDF.")
    else:
        st.markdown("Download a PDF report built strictly from your persisted profile, target career readiness, skill gap, saved roadmap, and evaluations.")

        profile_courses = (
            utils.get_recommendations_for_skills(top_match["skills_gap"].get("need_to_learn", []))
            if top_match["skills_gap"].get("need_to_learn")
            else utils.get_recommended_courses_for_career(target_career_name)
        )

        ats_summary_txt = f"{int(round(latest_ats_score))}/100" if latest_ats_score is not None else "Not yet audited"
        int_summary_txt = f"{round(float(latest_interview_score), 1)}/100" if latest_interview_score is not None else "Not yet completed"
        st.caption(
            f"Target: **{target_career_name}** (Pinned) | "
            f"Readiness: **{readiness_data['readiness_score']}/100** | "
            f"ATS: **{ats_summary_txt}** | Interview: **{int_summary_txt}**"
        )

        pdf_bytes = report_generator.build_pdf_report(
            st.session_state.name,
            {
                "logic": logic if logic is not None else "Not assessed",
                "creativity": creativity if creativity is not None else "Not assessed",
                "communication": communication if communication is not None else "Not assessed",
            },
            user_skills,
            target_career_name,
            top_match["match_percentage"],
            top_match["skills_gap"],
            saved_roadmap,
            profile_courses,
            resume_ats=latest_ats_score,
            interview_score=latest_interview_score,
            readiness_data=readiness_data,
            roadmap_summary=roadmap_summary,
            is_pinned=is_pinned,
        )

        st.download_button(
            label="📥 Download Career Dossier PDF",
            data=pdf_bytes,
            file_name=f"{username}_career_dossier.pdf",
            mime="application/pdf",
            use_container_width=True,
            key=f"dl_dossier_{username}",
        )