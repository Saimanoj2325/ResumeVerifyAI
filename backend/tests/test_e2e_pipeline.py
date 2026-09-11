"""
End-to-end integration test for ResumeVerifyAI pipeline.
Tests: PDF upload → pipeline start → poll for report completion.
"""
import urllib.request
import urllib.parse
import urllib.error
import json
import time
import sys
import os

BASE = "http://localhost:8000"
PDF_PATH = os.path.join(os.path.dirname(__file__), "..", "dummy.pdf")


def upload_resume(pdf_path: str) -> str:
    """Upload PDF and return resume_id."""
    with open(pdf_path, "rb") as f:
        pdf_bytes = f.read()

    boundary = "PythonMultipartBoundary7a8b9c"
    CRLF = b"\r\n"
    body = (
        b"--" + boundary.encode() + CRLF
        + b'Content-Disposition: form-data; name="file"; filename="dummy.pdf"' + CRLF
        + b"Content-Type: application/pdf" + CRLF
        + CRLF
        + pdf_bytes
        + CRLF
        + b"--" + boundary.encode() + b"--" + CRLF
    )

    req = urllib.request.Request(
        f"{BASE}/api/upload/resume",
        data=body,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        method="POST",
    )
    res = urllib.request.urlopen(req, timeout=30)
    data = json.loads(res.read())
    return data["resume_id"], data.get("extracted_text", "")[:300]


def start_pipeline(resume_id: str, mode: str = "recruiter") -> str:
    """Start the verification pipeline and return session_id."""
    form_data = urllib.parse.urlencode({
        "resume_id": resume_id,
        "mode":      mode,
    }).encode()

    req = urllib.request.Request(
        f"{BASE}/api/verify/start",
        data=form_data,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    res = urllib.request.urlopen(req, timeout=30)
    data = json.loads(res.read())
    return data["session_id"], data.get("estimated_duration_seconds", 90)


def poll_report(session_id: str, timeout_s: int = 240) -> dict:
    """Poll until the report is ready or timeout."""
    deadline = time.time() + timeout_s
    poll_interval = 8

    while time.time() < deadline:
        time.sleep(poll_interval)
        try:
            req = urllib.request.Request(
                f"{BASE}/api/verify/report/{session_id}",
                method="GET",
            )
            res = urllib.request.urlopen(req, timeout=15)
            if res.status == 200:
                return json.loads(res.read())
        except urllib.error.HTTPError as e:
            if e.code == 202:
                elapsed = int(timeout_s - (deadline - time.time()))
                print(f"  [{elapsed}s elapsed] 202 – pipeline still processing...")
            else:
                print(f"  HTTP Error {e.code}: {e.read().decode()[:200]}")
        except Exception as e:
            print(f"  Poll error: {e}")

    raise TimeoutError(f"Report not ready after {timeout_s}s")


def main():
    print("\n" + "=" * 60)
    print("  ResumeVerifyAI – End-to-End Pipeline Test")
    print("=" * 60)

    # ── Step 1: Health Check ──────────────────────────────────────
    print("\n[1/4] Health Check...")
    try:
        res = urllib.request.urlopen(f"{BASE}/api/health", timeout=5)
        health = json.loads(res.read())
        print(f"      status={health.get('status')}  groq={health.get('groq_quota_remaining')}")
    except Exception as e:
        print(f"      FAILED: {e}")
        sys.exit(1)

    # ── Step 2: Upload Resume ─────────────────────────────────────
    print(f"\n[2/4] Uploading PDF: {PDF_PATH}")
    try:
        resume_id, preview = upload_resume(PDF_PATH)
        print(f"      resume_id : {resume_id}")
        print(f"      text preview: {preview[:120]}...")
    except Exception as e:
        print(f"      FAILED: {e}")
        sys.exit(1)

    # ── Step 3: Start Pipeline ────────────────────────────────────
    print("\n[3/4] Starting verification pipeline (recruiter mode)...")
    try:
        session_id, est = start_pipeline(resume_id, mode="recruiter")
        print(f"      session_id : {session_id}")
        print(f"      estimated  : {est}s")
    except Exception as e:
        print(f"      FAILED: {e}")
        sys.exit(1)

    # ── Step 4: Poll for Report ───────────────────────────────────
    print("\n[4/4] Polling for report (max 4 minutes)...")
    try:
        t0 = time.time()
        report = poll_report(session_id, timeout_s=240)
        elapsed = int(time.time() - t0)

        print(f"\n{'=' * 60}")
        print(f"  PIPELINE COMPLETE in ~{elapsed}s")
        print(f"{'=' * 60}")
        print(f"  candidate_name       : {report.get('candidate_name')}")
        print(f"  hire_confidence      : {report.get('hire_confidence')}")
        print(f"  justification        : {report.get('hire_confidence_justification', '')[:100]}")
        sc = report.get("scorecard", {})
        print(f"  scorecard            : {json.dumps(sc, indent=4)}")
        rf = report.get("role_fit", {})
        print(f"  role_fit             : {json.dumps(rf)}")
        print(f"  claims               : {len(report.get('claims', []))} extracted")
        print(f"  red_flags            : {len(report.get('red_flags', []))} found")
        print(f"  skill_assessments    : {len(report.get('skill_assessments', []))}")
        print(f"  interview_questions  : {len(report.get('interview_questions', []))}")
        print(f"  summary_recruiter[:200]:")
        print(f"    {report.get('summary_recruiter', '')[:200]}")
        print(f"\n  processing_duration_ms: {report.get('processing_duration_ms')} ms")
        print(f"\n  ✅ END-TO-END TEST PASSED\n")

    except TimeoutError as e:
        print(f"\n  ❌ TIMEOUT: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"\n  ❌ FAILED: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
