import streamlit as st
import plotly.graph_objects as go
import time
import os

# --- Page Config ---
st.set_page_config(
    page_title="ResumeVerify AI",
    layout="wide",
    page_icon="🔍",
    initial_sidebar_state="expanded",
)

# --- Custom CSS ---
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&display=swap');

/* Global Styles */
html, body, [class*="st-"] {
    font-family: 'Inter', sans-serif;
}
/* Prevent Material Icons from turning into raw text */
.material-symbols-rounded, .material-symbols-outlined, [data-testid="stIconMaterial"] {
    font-family: 'Material Symbols Rounded', sans-serif !important;
}

/* Main container */
.main .block-container {
    padding-top: 2rem;
    max-width: 1200px;
}

/* Header styling */
.app-header {
    text-align: center;
    padding: 1.5rem 0;
    margin-bottom: 1rem;
}
.app-header h1 {
    font-size: 2.2rem;
    font-weight: 800;
    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    margin-bottom: 0.3rem;
}
.app-header p {
    color: #8b8fa3;
    font-size: 1rem;
    font-weight: 400;
}

/* Sidebar styling */
section[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #1a1a2e 0%, #16213e 100%);
}
section[data-testid="stSidebar"] .stMarkdown p,
section[data-testid="stSidebar"] .stMarkdown label,
section[data-testid="stSidebar"] label {
    color: #c8cad0 !important;
}

/* Metric cards */
.metric-card {
    background: linear-gradient(135deg, #1e1e2f 0%, #2a2a3d 100%);
    border: 1px solid rgba(102, 126, 234, 0.2);
    border-radius: 16px;
    padding: 1.2rem 1rem;
    text-align: center;
    transition: transform 0.2s ease, box-shadow 0.2s ease;
}
.metric-card:hover {
    transform: translateY(-2px);
    box-shadow: 0 8px 25px rgba(102, 126, 234, 0.15);
}
.metric-value {
    font-size: 2rem;
    font-weight: 700;
    margin: 0.3rem 0;
}
.metric-label {
    font-size: 0.85rem;
    color: #8b8fa3;
    font-weight: 500;
    text-transform: uppercase;
    letter-spacing: 0.5px;
}

/* Verdict badges */
.verdict-badge {
    display: inline-block;
    padding: 4px 14px;
    border-radius: 20px;
    font-size: 0.8rem;
    font-weight: 600;
    letter-spacing: 0.5px;
}
.verdict-verified {
    background: rgba(0, 200, 81, 0.15);
    color: #00C851;
    border: 1px solid rgba(0, 200, 81, 0.3);
}
.verdict-partial {
    background: rgba(255, 136, 0, 0.15);
    color: #FF8800;
    border: 1px solid rgba(255, 136, 0, 0.3);
}
.verdict-unverifiable {
    background: rgba(255, 68, 68, 0.15);
    color: #FF4444;
    border: 1px solid rgba(255, 68, 68, 0.3);
}

/* Source badges */
.source-badge {
    display: inline-block;
    padding: 3px 10px;
    border-radius: 12px;
    font-size: 0.72rem;
    font-weight: 600;
    margin-right: 5px;
    letter-spacing: 0.3px;
}
.source-github {
    background: rgba(110, 64, 201, 0.2);
    color: #a78bfa;
    border: 1px solid rgba(110, 64, 201, 0.3);
}
.source-leetcode {
    background: rgba(255, 161, 22, 0.2);
    color: #FFA116;
    border: 1px solid rgba(255, 161, 22, 0.3);
}
.source-portfolio {
    background: rgba(0, 136, 204, 0.2);
    color: #38bdf8;
    border: 1px solid rgba(0, 136, 204, 0.3);
}

/* Risk flag */
.risk-flag {
    background: rgba(255, 68, 68, 0.1);
    border-left: 3px solid #FF4444;
    padding: 8px 14px;
    border-radius: 0 8px 8px 0;
    margin: 8px 0;
    font-size: 0.85rem;
    color: #FF4444;
}

/* Fix suggestion card */
.fix-card {
    background: rgba(102, 126, 234, 0.08);
    border: 1px solid rgba(102, 126, 234, 0.2);
    border-radius: 12px;
    padding: 1rem;
    margin-top: 10px;
}
.fix-card h4 {
    color: #667eea;
    margin-bottom: 8px;
    font-size: 0.9rem;
}
.fix-card p {
    font-size: 0.85rem;
    margin: 4px 0;
}

/* Progress bar custom colors */
.score-bar {
    height: 8px;
    border-radius: 4px;
    margin: 10px 0 20px 0;
    overflow: hidden;
    background: rgba(255,255,255,0.1);
}
.score-bar-fill {
    height: 100%;
    border-radius: 4px;
    transition: width 1s ease;
}

/* Expander styling */
.streamlit-expanderHeader {
    font-size: 0.95rem !important;
    font-weight: 500 !important;
}

/* Tab styling */
.stTabs [data-baseweb="tab-list"] {
    gap: 8px;
}
.stTabs [data-baseweb="tab"] {
    padding: 10px 24px;
    border-radius: 10px 10px 0 0;
    font-weight: 600;
}

/* Category separator */
.category-header {
    font-size: 1.1rem;
    font-weight: 700;
    color: #667eea;
    margin-top: 1.5rem;
    margin-bottom: 0.8rem;
    padding-bottom: 0.4rem;
    border-bottom: 2px solid rgba(102, 126, 234, 0.3);
    text-transform: capitalize;
}

/* JD Match cards */
.match-card {
    background: linear-gradient(135deg, #1e1e2f 0%, #2a2a3d 100%);
    border-radius: 16px;
    padding: 2rem;
    text-align: center;
    border: 1px solid rgba(102, 126, 234, 0.2);
}
.match-card .pct {
    font-size: 3rem;
    font-weight: 800;
}

/* Sidebar brand */
.sidebar-brand {
    text-align: center;
    padding: 1rem 0 1.5rem 0;
    border-bottom: 1px solid rgba(255,255,255,0.1);
    margin-bottom: 1.5rem;
}
.sidebar-brand h2 {
    font-size: 1.4rem;
    font-weight: 800;
    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    margin: 0;
}
.sidebar-brand p {
    font-size: 0.75rem;
    color: #8b8fa3;
    margin-top: 4px;
}
</style>
""", unsafe_allow_html=True)


# ===== HELPER FUNCTIONS =====

def get_verdict_emoji(verdict):
    return {"VERIFIED": "✅", "PARTIAL": "⚠️", "UNVERIFIABLE": "❌"}.get(verdict, "❓")


def get_verdict_class(verdict):
    return {
        "VERIFIED": "verdict-verified",
        "PARTIAL": "verdict-partial",
        "UNVERIFIABLE": "verdict-unverifiable",
    }.get(verdict, "verdict-unverifiable")


def get_source_class(source):
    if not isinstance(source, str):
        source = str(source)
    return {
        "github": "source-github",
        "leetcode": "source-leetcode",
        "portfolio": "source-portfolio",
    }.get(source.lower(), "source-portfolio")


def create_gauge_chart(confidence, verdict):
    """Create a Plotly gauge chart for a claim's confidence score."""
    color_map = {
        "VERIFIED": "#00C851",
        "PARTIAL": "#FF8800",
        "UNVERIFIABLE": "#FF4444",
    }
    bar_color = color_map.get(verdict, "#FF4444")

    fig = go.Figure(go.Indicator(
        mode="gauge+number",
        value=confidence,
        number={"suffix": "%", "font": {"size": 28, "color": "#e0e0e0"}},
        gauge={
            "axis": {"range": [0, 100], "tickwidth": 1, "tickcolor": "#444", "dtick": 25},
            "bar": {"color": bar_color, "thickness": 0.7},
            "bgcolor": "rgba(30,30,47,0.8)",
            "borderwidth": 0,
            "steps": [
                {"range": [0, 33], "color": "rgba(255,68,68,0.1)"},
                {"range": [33, 66], "color": "rgba(255,136,0,0.1)"},
                {"range": [66, 100], "color": "rgba(0,200,81,0.1)"},
            ],
        },
    ))
    fig.update_layout(
        height=180,
        margin=dict(l=20, r=20, t=30, b=10),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={"color": "#e0e0e0"},
    )
    return fig


def create_jd_bar_chart(verified_pct, unverified_pct):
    """Create a horizontal bar chart for JD match results."""
    missing_pct = max(0, 100 - verified_pct - unverified_pct)

    fig = go.Figure()
    fig.add_trace(go.Bar(
        y=["Match"],
        x=[verified_pct],
        name="Verified Match",
        orientation="h",
        marker_color="#00C851",
        text=[f"{verified_pct}%"],
        textposition="inside",
        textfont={"size": 14, "color": "white"},
    ))
    fig.add_trace(go.Bar(
        y=["Match"],
        x=[unverified_pct],
        name="Unverified Match",
        orientation="h",
        marker_color="#FF8800",
        text=[f"{unverified_pct}%"],
        textposition="inside",
        textfont={"size": 14, "color": "white"},
    ))
    fig.add_trace(go.Bar(
        y=["Match"],
        x=[missing_pct],
        name="Missing",
        orientation="h",
        marker_color="#FF4444",
        text=[f"{missing_pct}%"],
        textposition="inside",
        textfont={"size": 14, "color": "white"},
    ))
    fig.update_layout(
        barmode="stack",
        height=120,
        margin=dict(l=0, r=20, t=30, b=10),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={"color": "#e0e0e0"},
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="center",
            x=0.5,
            font={"size": 12},
        ),
        xaxis=dict(showgrid=False, showticklabels=False, range=[0, 100]),
        yaxis=dict(showgrid=False, showticklabels=False),
    )
    return fig


# ===== SIDEBAR =====
with st.sidebar:
    st.markdown("""
    <div class="sidebar-brand">
        <h2>🔍 ResumeVerify AI</h2>
        <p>RAG-Powered Credibility Platform</p>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("#### 🔗 Data Sources")
    github_username = st.text_input(
        "GitHub Username",
        placeholder="e.g., torvalds",
        key="github_input",
    )
    leetcode_username = st.text_input(
        "LeetCode Username",
        placeholder="e.g., neal_wu",
        key="leetcode_input",
    )
    portfolio_urls_raw = st.text_area(
        "Portfolio / Project URLs",
        placeholder="https://yourportfolio.com\nhttps://project-demo.vercel.app",
        height=100,
        key="urls_input",
    )

    st.markdown("---")
    st.markdown("#### 📄 Resume")
    uploaded_file = st.file_uploader(
        "Upload Resume PDF",
        type=["pdf"],
        key="resume_uploader",
    )

    st.markdown("---")
    run_analysis = st.button(
        "🔍 Run Full Analysis",
        use_container_width=True,
        type="primary",
        key="run_btn",
    )

# ===== HEADER =====
st.markdown("""
<div class="app-header">
    <h1>🔍 ResumeVerify AI</h1>
    <p>RAG-Powered Resume Credibility & Intelligence Platform</p>
</div>
""", unsafe_allow_html=True)


# ===== RUN ANALYSIS PIPELINE =====
if run_analysis:
    # Validate inputs
    has_sources = bool(github_username or leetcode_username or (portfolio_urls_raw and portfolio_urls_raw.strip()))
    if not uploaded_file:
        st.error("⚠️ Please upload a resume PDF to continue.")
        st.stop()
    if not has_sources:
        st.error("⚠️ Please provide at least one data source (GitHub, LeetCode, or Portfolio URLs).")
        st.stop()

    # Import modules
    from sources.github_fetcher import fetch_github_content
    from sources.leetcode_fetcher import fetch_leetcode_content
    from sources.url_scraper import scrape_urls
    from core.resume_parser import extract_text, extract_claims
    from core.embedder import build_index, retrieve
    from core.verifier import verify_claim
    from features.fix_suggester import suggest_fix

    all_chunks = []

    # Step 1: Parse resume
    with st.spinner("📄 Parsing resume and extracting claims..."):
        resume_text = extract_text(uploaded_file)
        if not resume_text:
            st.error("Could not extract text from the uploaded PDF. The file may be scanned/image-based.")
            st.stop()
        st.info(f"📄 Extracted {len(resume_text)} characters from resume.")

        # Inline claim extraction with full debug visibility
        import json, re
        from groq import Groq as _Groq
        from dotenv import load_dotenv as _ld
        _ld()

        _api_key = os.getenv("GROQ_API_KEY")
        if not _api_key or _api_key == "your_key_here":
            st.error("❌ GROQ_API_KEY is not set. Update your `.env` file with a valid key.")
            st.stop()

        _client = _Groq(api_key=_api_key)
        _truncated = resume_text[:3500]
        _prompt = f"""You are a STRICT technical resume analyst. Extract ONLY core technical claims, specific projects, measurable metrics, and DSA achievements from this resume.

STRICT RULES:
1. IGNORE non-technical claims (e.g. GPA, course names, degrees, university names, soft skills like "team player", "leadership").
2. IGNORE contact info, hobbies, and generic background summaries.
3. ONLY extract hard technical skills, specific projects built, tools/frameworks used, algorithms/data structures achievements, or concrete technical metrics.
4. DO NOT extract anything that is not directly verifiable via code repositories or technical profiles.

For each valid technical claim, return a JSON object with:
- "claim": the specific claim text
- "category": one of "project", "skill", "metric", "tool", "achievement", "dsa"

Return ONLY a valid JSON array of objects. Example format:
[
  {{"claim": "Built a REST API using Flask and PostgreSQL", "category": "project"}},
  {{"claim": "Proficient in Python, C++, and JavaScript", "category": "skill"}}
]

Resume:
{_truncated}"""

        claims = []
        for _attempt in range(3):
            try:
                _response = _client.chat.completions.create(
                    model="llama-3.1-8b-instant",
                    messages=[
                        {"role": "system", "content": "You are a STRICT technical resume analyst. You ONLY extract hard technical claims, projects, tools, and metrics. You completely ignore GPA, degrees, soft skills, and generic info. Always respond with a JSON array of objects, each having 'claim' and 'category' keys. No other text."},
                        {"role": "user", "content": _prompt},
                    ],
                    temperature=0.1,
                    max_tokens=4000,
                )
                _raw = _response.choices[0].message.content.strip()

                # Try to parse JSON array from response
                _parsed = None
                # Direct parse
                try:
                    _parsed = json.loads(_raw)
                except json.JSONDecodeError:
                    pass
                # From code fences
                if _parsed is None:
                    for _pat in [r'```json\s*\n?(.*?)```', r'```\s*\n?(.*?)```']:
                        _m = re.findall(_pat, _raw, re.DOTALL)
                        for _match in _m:
                            try:
                                _parsed = json.loads(_match.strip())
                                break
                            except json.JSONDecodeError:
                                continue
                        if _parsed:
                            break
                # Bracket matching
                if _parsed is None:
                    _si = _raw.find('[')
                    _ei = _raw.rfind(']')
                    if _si != -1 and _ei > _si:
                        try:
                            _parsed = json.loads(_raw[_si:_ei+1])
                        except json.JSONDecodeError:
                            pass

                if isinstance(_parsed, list) and len(_parsed) > 0:
                    claims = [c for c in _parsed if isinstance(c, dict) and "claim" in c]
                    for c in claims:
                        if "category" not in c:
                            c["category"] = "general"
                    if claims:
                        st.success(f"✅ Extracted {len(claims)} claims from resume.")
                        break
                    else:
                        st.warning(f"Attempt {_attempt+1}: LLM returned a list but no valid claim objects.")
                        st.code(_raw[:500], language="json")
                else:
                    st.warning(f"Attempt {_attempt+1}: Could not parse JSON array from LLM response.")
                    st.code(_raw[:500], language="text")
            except Exception as _e:
                st.warning(f"Attempt {_attempt+1}: {type(_e).__name__}: {_e}")

        if not claims:
            st.error("❌ Failed to extract claims after 3 attempts. Check the debug output above.")
            st.stop()

    # Step 2: Fetch GitHub
    if github_username:
        with st.spinner("🐙 Fetching GitHub data..."):
            gh_data = fetch_github_content(github_username)
            if gh_data:
                all_chunks.extend([c["content"] for c in gh_data])
                st.toast(f"✅ Fetched {len(gh_data)} GitHub repos", icon="🐙")
            else:
                st.warning(f"⚠️ No GitHub data found for '{github_username}'. Continuing with other sources.")

    # Step 3: Fetch LeetCode
    if leetcode_username:
        with st.spinner("🧩 Fetching LeetCode stats..."):
            lc_data = fetch_leetcode_content(leetcode_username)
            if lc_data:
                all_chunks.extend([c["content"] for c in lc_data])
                st.toast(f"✅ Fetched LeetCode stats", icon="🧩")
            else:
                st.warning(f"⚠️ No LeetCode data found for '{leetcode_username}'. Profile may be private.")

    # Step 4: Scrape URLs
    portfolio_urls = [u.strip() for u in portfolio_urls_raw.split("\n") if u.strip()] if portfolio_urls_raw else []
    if portfolio_urls:
        with st.spinner("🌐 Scraping portfolio URLs..."):
            url_data = scrape_urls(portfolio_urls)
            if url_data:
                all_chunks.extend([c["content"] for c in url_data])
                st.toast(f"✅ Scraped {len(url_data)} URLs", icon="🌐")
            else:
                st.warning("⚠️ Could not scrape any content from the provided URLs.")

    # Step 5: Build knowledge index
    with st.spinner("🧠 Building knowledge index across all sources..."):
        if all_chunks:
            faiss_index, indexed_chunks = build_index(all_chunks)
        else:
            st.error("No external data could be fetched. Cannot verify claims.")
            st.stop()

    # Step 6: Verify claims
    verified_results = []
    fixes = {}
    if claims:
        progress_bar = st.progress(0, text="🔍 Verifying claims (this may take a minute)...")
        for i, claim in enumerate(claims):
            claim_text = claim.get("claim", "")
            evidence = retrieve(claim_text, indexed_chunks, faiss_index, top_k=4)
            result = verify_claim(claim, evidence)
            result["claim"] = claim_text
            result["category"] = claim.get("category", "general")
            verified_results.append(result)

            # Generate fix suggestions for non-verified claims
            if result.get("verdict") in ("PARTIAL", "UNVERIFIABLE"):
                fix = suggest_fix(claim_text, result["verdict"], evidence)
                fixes[str(i)] = fix

            progress_bar.progress(
                (i + 1) / len(claims),
                text=f"🔍 Verifying claim {i + 1}/{len(claims)}...",
            )
            time.sleep(0.1)  # Small delay for rate limiting

        progress_bar.empty()

    # Store results in session state
    st.session_state["analysis_done"] = True
    st.session_state["resume_text"] = resume_text
    st.session_state["claims"] = claims
    st.session_state["verified"] = verified_results
    st.session_state["fixes"] = fixes
    st.session_state["all_chunks"] = all_chunks

    st.success("✅ Analysis complete! View results in the tabs below.")
    st.balloons()


# ===== TABS =====
tab1, tab2, tab3 = st.tabs(["🔍 Credibility Audit", "💼 JD Match", "📄 Report"])

# ----- TAB 1: Credibility Audit -----
with tab1:
    if not st.session_state.get("analysis_done"):
        st.markdown("""
        <div style="text-align:center; padding:4rem 2rem; color:#8b8fa3;">
            <p style="font-size:3rem; margin-bottom:0.5rem;">🔍</p>
            <h3 style="color:#667eea; font-weight:700;">Ready to Verify</h3>
            <p>Upload your resume and provide data sources in the sidebar, then click <b>Run Full Analysis</b>.</p>
        </div>
        """, unsafe_allow_html=True)
    else:
        verified = st.session_state.get("verified", [])
        claims = st.session_state.get("claims", [])
        fixes = st.session_state.get("fixes", {})

        # Calculate metrics
        if verified:
            confidences = [v.get("confidence", 0) for v in verified]
            overall_score = sum(confidences) / len(confidences)
        else:
            overall_score = 0

        verified_count = sum(1 for v in verified if v.get("verdict") == "VERIFIED")
        partial_count = sum(1 for v in verified if v.get("verdict") == "PARTIAL")
        unverifiable_count = sum(1 for v in verified if v.get("verdict") == "UNVERIFIABLE")

        # Top metric cards
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            score_color = "#00C851" if overall_score > 75 else ("#FF8800" if overall_score >= 50 else "#FF4444")
            st.markdown(f"""
            <div class="metric-card">
                <div class="metric-label">Credibility Score</div>
                <div class="metric-value" style="color:{score_color};">{overall_score:.0f}%</div>
            </div>
            """, unsafe_allow_html=True)
        with col2:
            st.markdown(f"""
            <div class="metric-card">
                <div class="metric-label">✅ Verified</div>
                <div class="metric-value" style="color:#00C851;">{verified_count}</div>
            </div>
            """, unsafe_allow_html=True)
        with col3:
            st.markdown(f"""
            <div class="metric-card">
                <div class="metric-label">⚠️ Partial</div>
                <div class="metric-value" style="color:#FF8800;">{partial_count}</div>
            </div>
            """, unsafe_allow_html=True)
        with col4:
            st.markdown(f"""
            <div class="metric-card">
                <div class="metric-label">❌ Unverifiable</div>
                <div class="metric-value" style="color:#FF4444;">{unverifiable_count}</div>
            </div>
            """, unsafe_allow_html=True)

        # Credibility progress bar
        bar_color = "#00C851" if overall_score > 75 else ("#FF8800" if overall_score >= 50 else "#FF4444")
        st.markdown(f"""
        <div class="score-bar">
            <div class="score-bar-fill" style="width:{overall_score}%; background: linear-gradient(90deg, {bar_color}88, {bar_color});"></div>
        </div>
        """, unsafe_allow_html=True)

        # Group claims by category
        categories = {}
        for i, v in enumerate(verified):
            cat = v.get("category", "general")
            if cat not in categories:
                categories[cat] = []
            categories[cat].append((i, v))

        category_icons = {
            "project": "🚀",
            "skill": "💡",
            "metric": "📊",
            "tool": "🔧",
            "achievement": "🏆",
            "dsa": "🧮",
            "general": "📋",
        }

        for cat, items in categories.items():
            icon = category_icons.get(cat, "📋")
            st.markdown(f'<div class="category-header">{icon} {cat}</div>', unsafe_allow_html=True)

            for idx, v in items:
                verdict = v.get("verdict", "UNVERIFIABLE")
                confidence = v.get("confidence", 0)
                reasoning = v.get("reasoning", "N/A")
                sources = v.get("supporting_sources", [])
                risk_flag = v.get("risk_flag", False)
                claim_text = v.get("claim", "Unknown claim")
                emoji = get_verdict_emoji(verdict)

                short_claim = claim_text[:80] + "..." if len(claim_text) > 80 else claim_text
                with st.expander(f"{emoji} {short_claim}", expanded=False):
                    st.markdown(f"**Full Claim:** {claim_text}")
                    left_col, right_col = st.columns([1, 2])

                    with left_col:
                        fig = create_gauge_chart(confidence, verdict)
                        st.plotly_chart(fig, use_container_width=True, key=f"gauge_{idx}")

                    with right_col:
                        verdict_cls = get_verdict_class(verdict)
                        st.markdown(
                            f'<span class="verdict-badge {verdict_cls}">{verdict}</span>',
                            unsafe_allow_html=True,
                        )
                        st.markdown(f"**Reasoning:** {reasoning}")

                        # Source badges
                        if sources:
                            badge_html = " ".join(
                                f'<span class="source-badge {get_source_class(s)}">{s}</span>'
                                for s in sources
                            )
                            st.markdown(f"**Sources:** {badge_html}", unsafe_allow_html=True)
                        else:
                            st.markdown("**Sources:** _None found_")

                        # Risk flag
                        if risk_flag:
                            st.markdown(
                                '<div class="risk-flag">⚠️ <b>RISK FLAG:</b> This claim may be inflated or exaggerated</div>',
                                unsafe_allow_html=True,
                            )

                        # Fix suggestion
                        fix = fixes.get(str(idx))
                        if fix and verdict in ("PARTIAL", "UNVERIFIABLE"):
                            st.markdown(f"""
                            <div class="fix-card">
                                <h4>💡 Improvement Suggestion</h4>
                                <p><b>Rewritten Claim:</b> {fix.get('rewritten_claim', 'N/A')}</p>
                                <p><b>GitHub Action:</b> {fix.get('github_action', 'N/A')}</p>
                                <p><b>Should Remove:</b> {'🔴 Yes, consider removing' if fix.get('should_remove') else '🟢 No, keep with improvements'}</p>
                            </div>
                            """, unsafe_allow_html=True)


# ----- TAB 2: JD Match -----
with tab2:
    if not st.session_state.get("analysis_done"):
        st.markdown("""
        <div style="text-align:center; padding:4rem 2rem; color:#8b8fa3;">
            <p style="font-size:3rem; margin-bottom:0.5rem;">💼</p>
            <h3 style="color:#667eea; font-weight:700;">JD Match Analysis</h3>
            <p>Run the credibility audit first, then paste a job description here to see how well your verified claims match.</p>
        </div>
        """, unsafe_allow_html=True)
    else:
        st.markdown("### 💼 Job Description Match Analysis")
        st.markdown("_Paste a job description to see how your **verified** resume claims match up._")

        jd_text = st.text_area(
            "Paste Job Description here",
            placeholder="Paste the full job description text here...",
            height=200,
            key="jd_input",
        )

        analyze_jd = st.button("🔍 Analyze JD Match", type="primary", key="jd_btn")

        if analyze_jd and jd_text:
            from features.jd_matcher import match_jd

            verified = st.session_state.get("verified", [])

            with st.spinner("🔍 Matching claims against job description..."):
                jd_result = match_jd(verified, jd_text)
                st.session_state["jd_result"] = jd_result

        jd_result = st.session_state.get("jd_result")
        if jd_result:
            verified_pct = jd_result.get("verified_match_pct", 0)
            unverified_pct = jd_result.get("unverified_match_pct", 0)

            # Two big metric cards
            jd_col1, jd_col2 = st.columns(2)
            with jd_col1:
                st.markdown(f"""
                <div class="match-card">
                    <div class="metric-label">✅ Verified Match</div>
                    <div class="pct" style="color:#00C851;">{verified_pct}%</div>
                </div>
                """, unsafe_allow_html=True)
            with jd_col2:
                st.markdown(f"""
                <div class="match-card">
                    <div class="metric-label">⚠️ Unverified Match</div>
                    <div class="pct" style="color:#FF8800;">{unverified_pct}%</div>
                </div>
                """, unsafe_allow_html=True)

            st.markdown("<br>", unsafe_allow_html=True)

            # Bar chart
            fig = create_jd_bar_chart(verified_pct, unverified_pct)
            st.plotly_chart(fig, use_container_width=True, key="jd_bar")

            # Risky claims warning
            risky = jd_result.get("risky_claims", [])
            if risky:
                risky_list = "\n".join(f"- {r}" for r in risky)
                st.warning(f"**⚠️ You may be overselling these skills:**\n{risky_list}")

            # Missing skills info
            missing = jd_result.get("missing_skills", [])
            if missing:
                missing_list = "\n".join(f"- {m}" for m in missing)
                st.info(f"**📋 Missing from your resume:**\n{missing_list}")

            # Summary
            summary = jd_result.get("summary", "")
            if summary:
                st.markdown(f"### 📝 Analysis Summary")
                st.markdown(summary)

        elif analyze_jd and not jd_text:
            st.warning("Please paste a job description first.")


# ----- TAB 3: Report -----
with tab3:
    if not st.session_state.get("analysis_done"):
        st.markdown("""
        <div style="text-align:center; padding:4rem 2rem; color:#8b8fa3;">
            <p style="font-size:3rem; margin-bottom:0.5rem;">📄</p>
            <h3 style="color:#667eea; font-weight:700;">Credibility Report</h3>
            <p>Run the analysis first, then download a comprehensive PDF audit report.</p>
        </div>
        """, unsafe_allow_html=True)
    else:
        st.markdown("### 📄 Credibility Audit Report")

        verified = st.session_state.get("verified", [])
        claims = st.session_state.get("claims", [])
        fixes = st.session_state.get("fixes", {})
        jd_result = st.session_state.get("jd_result")

        # Summary stats
        if verified:
            confidences = [v.get("confidence", 0) for v in verified]
            overall_score = sum(confidences) / len(confidences)
        else:
            overall_score = 0

        verified_count = sum(1 for v in verified if v.get("verdict") == "VERIFIED")
        partial_count = sum(1 for v in verified if v.get("verdict") == "PARTIAL")
        unverifiable_count = sum(1 for v in verified if v.get("verdict") == "UNVERIFIABLE")

        # Display summary
        st.markdown(f"""
        | Metric | Value |
        |--------|-------|
        | **Overall Credibility Score** | {overall_score:.0f}% |
        | **Total Claims Analyzed** | {len(verified)} |
        | **✅ Verified** | {verified_count} |
        | **⚠️ Partial** | {partial_count} |
        | **❌ Unverifiable** | {unverifiable_count} |
        """)

        if jd_result:
            st.markdown(f"""
            | JD Match Metric | Value |
            |-----------------|-------|
            | **Verified Match** | {jd_result.get('verified_match_pct', 0)}% |
            | **Unverified Match** | {jd_result.get('unverified_match_pct', 0)}% |
            | **Missing Skills** | {len(jd_result.get('missing_skills', []))} |
            """)

        st.markdown("---")

        # Report preview
        st.markdown("#### 📋 Report Preview")
        for i, v in enumerate(verified):
            verdict = v.get("verdict", "UNVERIFIABLE")
            emoji = get_verdict_emoji(verdict)
            claim_text = v.get("claim", "Unknown")
            confidence = v.get("confidence", 0)
            reasoning = v.get("reasoning", "")
            st.markdown(
                f"**{emoji} [{verdict}]** {claim_text}  \n"
                f"_Confidence: {confidence}% — {reasoning}_"
            )

        st.markdown("---")

        # Download button
        from features.report_generator import generate_pdf

        report_data = {
            "claims": claims,
            "verified": verified,
            "fixes": fixes,
            "jd_result": jd_result,
        }

        pdf_bytes = generate_pdf(report_data)

        st.download_button(
            label="📄 Download Full PDF Report",
            data=pdf_bytes,
            file_name="resumeverify_report.pdf",
            mime="application/pdf",
            use_container_width=True,
            type="primary",
            key="download_report_btn",
        )
