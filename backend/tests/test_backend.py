import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.services.pdf_parser import extract_sections
from app.services.ast_analyzer import score_complexity, detect_patterns

client = TestClient(app)

def test_health_endpoint():
    """Verify that health check route returns expected format and passes rate limiter."""
    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert "version" in data
    assert "groq_quota_remaining" in data

def test_section_splitting():
    """Verify that section map parser separates header blocks correctly."""
    mock_resume = """
    John Doe
    experience
    Built a REST API using Flask
    projects
    weather application in python
    skills
    Python, Javascript, Git
    """
    sections = extract_sections(mock_resume)
    assert "experience" in sections
    assert "projects" in sections
    assert "skills" in sections
    assert "Flask" in sections["experience"]
    assert "weather" in sections["projects"]
    assert "Python" in sections["skills"]

def test_ast_complexity_calculator():
    """Verify cyclomatic complexity logic on a mock python function."""
    mock_code = """
def simple_function(x):
    if x > 10:
        return True
    return False
"""
    result = score_complexity(mock_code)
    assert result["average_complexity"] == 2.0
    assert "simple_function" in result["functions"]
    assert result["functions"]["simple_function"] == 2

def test_ast_pattern_detector():
    """Verify coding patterns detection using AST."""
    mock_code = """
import os

class DatabaseClient:
    async def connect(self):
        try:
            url = os.getenv("DB_URL")
            print("Connecting to", url)
        except Exception as e:
            print("Failed to connect", e)
"""
    patterns = detect_patterns(mock_code)
    assert patterns["has_oop"] is True
    assert patterns["has_async"] is True
    assert patterns["has_try_except"] is True
    assert patterns["has_env_vars"] is True
    assert patterns["hardcoded_secrets"] is False
