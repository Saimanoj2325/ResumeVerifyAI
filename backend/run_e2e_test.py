"""
Quick E2E integration test – run directly from backend/ directory.
Usage: python run_e2e_test.py
"""
import urllib.request
import urllib.parse
import urllib.error
import json
import time
import sys

# Force UTF-8 stdout for Windows terminals
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

BASE = "http://localhost:8000"
PDF_PATH = r"d:\ResumeVerifyAI\dummy.pdf"


def multipart_upload(url, field_name, filename, file_bytes, content_type="application/pdf"):
    boundary = b"MultipartBoundary8a7b6c5d"
    CRLF = b"\r\n"
    body = (
        b"--" + boundary + CRLF
        + f'Content-Disposition: form-data; name="{field_name}"; filename="{filename}"'.encode() + CRLF
        + f"Content-Type: {content_type}".encode() + CRLF
        + CRLF
        + file_bytes + CRLF
        + b"--" + boundary + b"--" + CRLF
    )
    req = urllib.request.Request(
        url, data=body,
        headers={"Content-Type": "multipart/form-data; boundary=" + boundary.decode()},
        method="POST"
    )
    return urllib.request.urlopen(req, timeout=30)


print("\n" + "=" * 60)
print("  ResumeVerifyAI – End-to-End Pipeline Test")
print("=" * 60)

# Health
print("\n[1/4] Health check...")
h = json.loads(urllib.request.urlopen(f"{BASE}/api/health", timeout=5).read())
print(f"      {h}")
assert h["status"] == "healthy", "Health check failed!"

# Upload PDF
print(f"\n[2/4] Uploading: {PDF_PATH}")
with open(PDF_PATH, "rb") as f:
    pdf_bytes = f.read()

res = multipart_upload(f"{BASE}/api/upload/resume", "file", "dummy.pdf", pdf_bytes)
upload = json.loads(res.read())
resume_id = upload["resume_id"]
print(f"      resume_id  : {resume_id}")
print(f"      text[0:120]: {upload.get('extracted_text','')[:120]}")

# Start pipeline
print("\n[3/4] Starting pipeline (recruiter mode, no github/leetcode)...")
form = urllib.parse.urlencode({"resume_id": resume_id, "mode": "recruiter"}).encode()
req = urllib.request.Request(
    f"{BASE}/api/verify/start", data=form,
    headers={"Content-Type": "application/x-www-form-urlencoded"}, method="POST"
)
start = json.loads(urllib.request.urlopen(req, timeout=30).read())
session_id = start["session_id"]
print(f"      session_id : {session_id}")
print(f"      estimated  : {start.get('estimated_duration_seconds')}s")

# Poll
print("\n[4/4] Polling for report (max 4 min)...")
deadline = time.time() + 240
attempt = 0
while time.time() < deadline:
    time.sleep(8)
    attempt += 1
    try:
        res3 = urllib.request.urlopen(f"{BASE}/api/verify/report/{session_id}", timeout=15)
        if res3.status == 200:
            report = json.loads(res3.read())
            elapsed = attempt * 8
            print(f"\n{'=' * 60}")
            print(f"  PIPELINE COMPLETE after ~{elapsed}s")
            print(f"{'=' * 60}")
            print(f"  candidate_name   : {report.get('candidate_name')}")
            print(f"  hire_confidence  : {report.get('hire_confidence')}")
            sc = report.get("scorecard", {})
            print(f"  scorecard:")
            for k, v in sc.items():
                print(f"    {k:20s}: {v}")
            print(f"  claims           : {len(report.get('claims', []))} extracted")
            print(f"  red_flags        : {len(report.get('red_flags', []))} found")
            print(f"  skill_assessments: {len(report.get('skill_assessments', []))}")
            print(f"  interview_q      : {len(report.get('interview_questions', []))}")
            summ = report.get("summary_recruiter", "")
            print(f"  summary[:200]    : {summ[:200]}")
            print(f"\n  duration         : {report.get('processing_duration_ms')} ms")
            print(f"  [PASS] END-TO-END TEST PASSED\n")
            sys.exit(0)
    except urllib.error.HTTPError as e:
        if e.code == 202:
            print(f"  [{attempt * 8}s] 202 – processing...")
        else:
            print(f"  [{attempt * 8}s] HTTP {e.code}")
    except Exception as ex:
        print(f"  [{attempt * 8}s] {ex}")

print("[FAIL] TIMEOUT - report not ready after 4 minutes")
sys.exit(1)
