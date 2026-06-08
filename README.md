# 🔍 ResumeVerify AI

**ResumeVerify AI** is a RAG-powered Resume Credibility & Intelligence Platform. It takes a candidate's resume and automatically verifies the technical claims and achievements against their real-world data sources (GitHub, LeetCode, and personal portfolios). 

Instead of manually checking if a candidate actually built what they claim or if their skills match a Job Description (JD), ResumeVerify AI uses Large Language Models (LLMs) and Vector Databases to perform a rigorous credibility audit.

---

## ✨ Features

- **Automated Claim Extraction:** Parses uploaded PDF resumes and intelligently extracts technical claims (Projects, Skills, Metrics, Tools, DSA achievements).
- **Multi-Source Data Fetching:** Automatically pulls real-world evidence from:
  - 🐙 **GitHub:** Repositories, descriptions, and languages.
  - 🧩 **LeetCode:** Profile statistics, solved problems, and contest ratings.
  - 🌐 **Portfolios:** Scrapes text from provided personal websites or project URLs.
- **RAG Verification Engine:** Uses `sentence-transformers` and `FAISS` to build a localized vector knowledge base of the candidate's external data, then uses an LLM strict-verifier to cross-reference each resume claim against the evidence.
- **Credibility Scoring:** Scores each claim as `VERIFIED`, `PARTIAL`, or `UNVERIFIABLE`, complete with a confidence percentage and reasoning.
- **JD Matching:** Paste a Job Description to see how well the *verified* claims match the requirements, highlighting risky claims and missing skills.
- **PDF Report Generation:** Export a detailed, professional PDF Credibility Audit Report.
- **Improvement Suggestions:** Provides actionable feedback and rewritten claims for anything that cannot be verified.

---

## 🛠️ Tech Stack

- **Frontend UI:** Streamlit, Streamlit-Extras, Plotly
- **LLM / AI:** Groq API (`llama-3.1-8b-instant`)
- **RAG / Embeddings:** `sentence-transformers` (`all-MiniLM-L6-v2`), FAISS (CPU)
- **Data Ingestion:** `pdfplumber` (PDFs), `requests` + `beautifulsoup4` (Scraping), GitHub API, LeetCode GraphQL API
- **Reporting:** `fpdf2`

---

## 🚀 Getting Started

### 1. Prerequisites
Ensure you have Python 3.8+ installed on your system.

### 2. Clone the Repository
```bash
git clone https://github.com/yourusername/ResumeVerifyAI.git
cd ResumeVerifyAI
```

### 3. Install Dependencies
```bash
pip install -r requirements.txt
```

### 4. Environment Variables
Create a `.env` file in the root directory and add your Groq API key:
```env
GROQ_API_KEY=your_groq_api_key_here
```
*(You can get a free API key from [GroqCloud](https://console.groq.com/keys))*

### 5. Run the Application
```bash
streamlit run app.py
```
The application will launch in your default web browser at `http://localhost:8501`.

---

## 💡 How to Use

1. **Upload Resume:** Upload a candidate's resume in PDF format.
2. **Provide Sources:** Enter their GitHub username, LeetCode username, or personal portfolio URLs in the sidebar.
3. **Run Analysis:** Click "Run Full Analysis". The platform will extract claims, build the knowledge graph, and verify everything.
4. **View Audit:** Explore the *Credibility Audit* tab to see the breakdown of verified vs. unverifiable claims.
5. **Match JD:** Go to the *JD Match* tab and paste a job description to see how their verified skills stack up.
6. **Download Report:** Go to the *Report* tab to download a comprehensive PDF summary.

---

## ⚠️ Disclaimer
This tool uses LLMs to verify data. While strict prompting is used, AI can occasionally hallucinate or miss obscure evidence. Always use the generated report as a supporting tool rather than an absolute source of truth.
