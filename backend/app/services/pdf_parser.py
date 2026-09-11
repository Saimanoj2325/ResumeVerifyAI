import fitz  # PyMuPDF
from typing import Dict, Tuple
import re

def parse_resume_pdf(pdf_bytes: bytes) -> Tuple[str, Dict[str, str]]:
    """
    Parses a PDF resume using PyMuPDF (fitz).
    Returns a tuple containing:
      1. The full raw text of the resume.
      2. A dictionary mapping section headers (e.g., experience, projects, skills) to their content.
    """
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    full_text = ""
    for page in doc:
        page_text = page.get_text()
        if page_text:
            full_text += page_text + "\n"
    doc.close()
    
    raw_text = full_text.strip()
    section_map = extract_sections(raw_text)
    
    return raw_text, section_map

def extract_sections(text: str) -> Dict[str, str]:
    """
    Splits the resume text into logical sections based on common headers.
    """
    # Key sections we look for in technical resumes
    section_headers = {
        "summary": ["summary", "profile", "objective", "professional summary"],
        "experience": ["experience", "employment", "work history", "professional experience", "work experience"],
        "projects": ["projects", "personal projects", "academic projects", "technical projects"],
        "skills": ["skills", "technical skills", "languages", "technologies", "expertise"],
        "education": ["education", "academic background", "academic credentials"],
        "achievements": ["achievements", "awards", "honors", "accomplishments", "certifications"]
    }
    
    # We find where these headers appear in the text
    lines = text.split("\n")
    current_section = "general"
    sections = {current_section: []}
    
    # Flatten matching phrases for easy checking
    header_keywords = {}
    for canonical_name, aliases in section_headers.items():
        for alias in aliases:
            header_keywords[alias.lower()] = canonical_name

    for line in lines:
        cleaned_line = line.strip().lower()
        # Remove trailing/leading bullet characters, colons, or punctuation
        cleaned_line = re.sub(r'^[\s\-\*\•\d\.\)\(]+', '', cleaned_line)
        cleaned_line = re.sub(r'[\:\s]+$', '', cleaned_line).strip()
        
        # Check if the line matches a section header
        matched_section = None
        if len(cleaned_line) < 30:  # Headers are usually short
            for key, canonical in header_keywords.items():
                # Exact match or starts with keyword if it's the start of line
                if cleaned_line == key or cleaned_line.startswith(key + " ") or cleaned_line.endswith(" " + key):
                    matched_section = canonical
                    break
        
        if matched_section:
            current_section = matched_section
            if current_section not in sections:
                sections[current_section] = []
        else:
            sections[current_section].append(line)
            
    # Reassemble strings
    return {k: "\n".join(v).strip() for k, v in sections.items() if v}
