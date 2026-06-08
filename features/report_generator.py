from fpdf import FPDF
import io
import re

def safe_text(text):
    """Sanitize text for FPDF: encode to latin-1 and break extremely long unbreakable words."""
    if not text:
        return ""
    text = str(text).encode('latin-1', 'replace').decode('latin-1')
    # Insert a space into any unbroken sequence of 40 characters (like long URLs)
    return re.sub(r'(\S{40})', r'\1 ', text)

def generate_pdf(results):
    """Generate a PDF credibility audit report."""
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    # --- Header ---
    pdf.set_font("Helvetica", "B", 20)
    pdf.set_text_color(41, 128, 185)
    pdf.cell(0, 15, "ResumeVerify AI", ln=True, align="C")
    pdf.set_font("Helvetica", "", 12)
    pdf.set_text_color(100, 100, 100)
    pdf.cell(0, 8, "Credibility Audit Report", ln=True, align="C")
    pdf.ln(10)

    # --- Overall Score ---
    claims = results.get("claims", [])
    verified_results = results.get("verified", [])

    if verified_results:
        confidences = [v.get("confidence", 0) for v in verified_results]
        overall_score = sum(confidences) / len(confidences) if confidences else 0
    else:
        overall_score = 0

    verified_count = sum(1 for v in verified_results if v.get("verdict") == "VERIFIED")
    partial_count = sum(1 for v in verified_results if v.get("verdict") == "PARTIAL")
    unverifiable_count = sum(1 for v in verified_results if v.get("verdict") == "UNVERIFIABLE")

    pdf.set_font("Helvetica", "B", 16)
    pdf.set_text_color(0, 0, 0)
    pdf.cell(0, 10, f"Overall Credibility Score: {overall_score:.0f}%", ln=True)
    pdf.ln(5)

    # --- Summary Table ---
    pdf.set_font("Helvetica", "B", 12)
    pdf.set_fill_color(41, 128, 185)
    pdf.set_text_color(255, 255, 255)
    col_w = 47
    pdf.cell(col_w, 10, "Total Claims", border=1, fill=True, align="C")
    pdf.cell(col_w, 10, "Verified", border=1, fill=True, align="C")
    pdf.cell(col_w, 10, "Partial", border=1, fill=True, align="C")
    pdf.cell(col_w, 10, "Unverifiable", border=1, fill=True, align="C")
    pdf.ln()

    pdf.set_font("Helvetica", "", 12)
    pdf.set_text_color(0, 0, 0)
    pdf.set_fill_color(240, 240, 240)
    pdf.cell(col_w, 10, str(len(verified_results)), border=1, fill=True, align="C")
    pdf.cell(col_w, 10, str(verified_count), border=1, fill=True, align="C")
    pdf.cell(col_w, 10, str(partial_count), border=1, fill=True, align="C")
    pdf.cell(col_w, 10, str(unverifiable_count), border=1, fill=True, align="C")
    pdf.ln(15)

    # --- Claim-by-Claim Breakdown ---
    pdf.set_font("Helvetica", "B", 14)
    pdf.set_text_color(41, 128, 185)
    pdf.cell(0, 10, "Claim-by-Claim Breakdown", ln=True)
    pdf.ln(3)

    for i, claim in enumerate(claims):
        if i < len(verified_results):
            v = verified_results[i]
        else:
            v = {"verdict": "UNVERIFIABLE", "confidence": 0, "reasoning": "N/A", "supporting_sources": [], "risk_flag": False}

        verdict = v.get("verdict", "UNVERIFIABLE")
        confidence = v.get("confidence", 0)
        reasoning = v.get("reasoning", "N/A")
        sources = v.get("supporting_sources", [])
        risk = v.get("risk_flag", False)

        # Verdict color
        if verdict == "VERIFIED":
            pdf.set_text_color(0, 200, 81)
        elif verdict == "PARTIAL":
            pdf.set_text_color(255, 136, 0)
        else:
            pdf.set_text_color(255, 68, 68)

        pdf.set_font("Helvetica", "B", 11)
        claim_text = safe_text(claim.get("claim", "Unknown claim"))
        # Truncate long claims
        if len(claim_text) > 100:
            claim_text = claim_text[:97] + "..."
        pdf.cell(0, 8, f"[{verdict}] {claim_text}", ln=True)

        pdf.set_text_color(80, 80, 80)
        pdf.set_font("Helvetica", "", 10)
        pdf.cell(0, 6, f"   Confidence: {confidence}% | Sources: {', '.join(sources) if sources else 'None'}", ln=True)

        # Safe multi_cell for reasoning
        reasoning_clean = safe_text(reasoning)
        pdf.multi_cell(0, 5, f"   Reasoning: {reasoning_clean}")

        if risk:
            pdf.set_text_color(255, 68, 68)
            pdf.cell(0, 6, "   ⚠ RISK FLAG: This claim may be inflated", ln=True)

        pdf.ln(3)

    # --- JD Match Section ---
    jd_result = results.get("jd_result")
    if jd_result:
        pdf.add_page()
        pdf.set_font("Helvetica", "B", 14)
        pdf.set_text_color(41, 128, 185)
        pdf.cell(0, 10, "JD Match Analysis", ln=True)
        pdf.ln(5)

        pdf.set_font("Helvetica", "", 12)
        pdf.set_text_color(0, 0, 0)
        pdf.cell(0, 8, f"Verified Match: {jd_result.get('verified_match_pct', 0)}%", ln=True)
        pdf.cell(0, 8, f"Unverified Match: {jd_result.get('unverified_match_pct', 0)}%", ln=True)
        pdf.ln(5)

        missing = jd_result.get("missing_skills", [])
        if missing:
            pdf.set_font("Helvetica", "B", 11)
            pdf.cell(0, 8, "Missing Skills:", ln=True)
            pdf.set_font("Helvetica", "", 10)
            for skill in missing:
                skill_clean = safe_text(skill)
                pdf.cell(0, 6, f"  - {skill_clean}", ln=True)
            pdf.ln(5)

        risky = jd_result.get("risky_claims", [])
        if risky:
            pdf.set_font("Helvetica", "B", 11)
            pdf.set_text_color(255, 136, 0)
            pdf.cell(0, 8, "Risky Claims (match JD but unverified):", ln=True)
            pdf.set_font("Helvetica", "", 10)
            for rc in risky:
                rc_clean = safe_text(rc)
                pdf.cell(0, 6, f"  - {rc_clean}", ln=True)
            pdf.ln(5)

        summary = jd_result.get("summary", "")
        if summary:
            pdf.set_text_color(0, 0, 0)
            pdf.set_font("Helvetica", "", 11)
            summary_clean = safe_text(summary)
            pdf.multi_cell(0, 6, f"Summary: {summary_clean}")

    # --- Fix Suggestions ---
    fixes = results.get("fixes", {})
    if fixes:
        pdf.add_page()
        pdf.set_font("Helvetica", "B", 14)
        pdf.set_text_color(41, 128, 185)
        pdf.cell(0, 10, "Fix Suggestions for Non-Verified Claims", ln=True)
        pdf.ln(5)

        for idx_str, fix in fixes.items():
            pdf.set_font("Helvetica", "B", 11)
            pdf.set_text_color(0, 0, 0)

            rewritten = safe_text(fix.get("rewritten_claim", ""))
            github_action = safe_text(fix.get("github_action", ""))
            should_remove = fix.get("should_remove", False)

            pdf.cell(0, 8, f"Claim #{idx_str}:", ln=True)
            pdf.set_font("Helvetica", "", 10)
            pdf.multi_cell(0, 5, f"  Rewritten: {rewritten}")
            pdf.multi_cell(0, 5, f"  GitHub Action: {github_action}")
            if should_remove:
                pdf.set_text_color(255, 68, 68)
                pdf.cell(0, 6, "  Recommendation: REMOVE this claim", ln=True)
            pdf.ln(5)

    # Output as bytes
    pdf_bytes = pdf.output()
    return bytes(pdf_bytes)
