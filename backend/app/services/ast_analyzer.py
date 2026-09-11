import ast
from typing import Dict, Any, List

class ComplexityVisitor(ast.NodeVisitor):
    """
    AST Visitor to calculate Cyclomatic Complexity of Python code.
    Complexity = Number of decision points + 1.
    """
    def __init__(self):
        self.complexity = 1

    def visit_If(self, node):
        self.complexity += 1
        self.generic_visit(node)

    def visit_For(self, node):
        self.complexity += 1
        self.generic_visit(node)

    def visit_While(self, node):
        self.complexity += 1
        self.generic_visit(node)

    def visit_ExceptHandler(self, node):
        self.complexity += 1
        self.generic_visit(node)

    def visit_BoolOp(self, node):
        # E.g. x and y -> counts as another decision point
        if isinstance(node.op, (ast.And, ast.Or)):
            self.complexity += len(node.values) - 1
        self.generic_visit(node)

    def visit_ListComp(self, node):
        self.complexity += 1
        self.generic_visit(node)

    def visit_DictComp(self, node):
        self.complexity += 1
        self.generic_visit(node)

    def visit_SetComp(self, node):
        self.complexity += 1
        self.generic_visit(node)

    def visit_GeneratorExp(self, node):
        self.complexity += 1
        self.generic_visit(node)


class PatternVisitor(ast.NodeVisitor):
    """
    AST Visitor to detect advanced coding patterns, proper error handling, 
    and configuration practices in Python files.
    """
    def __init__(self):
        self.has_oop = False
        self.has_async = False
        self.has_decorators = False
        self.has_try_except = False
        self.has_env_vars = False
        self.hardcoded_secrets_found = False
        self.decorators_list = []
        
    def visit_ClassDef(self, node):
        self.has_oop = True
        self.generic_visit(node)

    def visit_AsyncFunctionDef(self, node):
        self.has_async = True
        self.generic_visit(node)

    def visit_FunctionDef(self, node):
        if node.decorator_list:
            self.has_decorators = True
            for dec in node.decorator_list:
                if isinstance(dec, ast.Name):
                    self.decorators_list.append(dec.id)
                elif isinstance(dec, ast.Call) and isinstance(dec.func, ast.Name):
                    self.decorators_list.append(dec.func.id)
        self.generic_visit(node)

    def visit_Try(self, node):
        self.has_try_except = True
        self.generic_visit(node)

    def visit_Call(self, node):
        # Look for os.getenv, os.environ.get, or os.environ[...]
        if isinstance(node.func, ast.Attribute):
            if isinstance(node.func.value, ast.Name) and node.func.value.id == "os":
                if node.func.attr in ["getenv", "environ"]:
                    self.has_env_vars = True
        
        # Check for hardcoded API keys or credentials passed directly
        # E.g. client = OpenAI(api_key="sk-...")
        for kw in node.keywords:
            if kw.arg in ["api_key", "secret", "password", "token"]:
                if isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, str):
                    val = kw.value.value
                    if len(val) > 10 and not val.startswith("$") and not val.upper().startswith("ENV"):
                        self.hardcoded_secrets_found = True
                        
        self.generic_visit(node)


def score_complexity(file_content: str) -> Dict[str, Any]:
    """
    Parses Python content and scores Cyclomatic Complexity.
    Returns details on overall complexity, maximum function complexity, and details.
    """
    try:
        tree = ast.parse(file_content)
    except SyntaxError:
        return {"average_complexity": 1.0, "max_complexity": 1.0, "error": "SyntaxError"}

    # Track complexity per function
    func_complexities = {}
    
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            visitor = ComplexityVisitor()
            visitor.visit(node)
            func_complexities[node.name] = visitor.complexity

    if not func_complexities:
        # No functions, calculate module-level complexity
        visitor = ComplexityVisitor()
        visitor.visit(tree)
        return {
            "average_complexity": float(visitor.complexity),
            "max_complexity": float(visitor.complexity),
            "functions": {}
        }

    avg_complexity = sum(func_complexities.values()) / len(func_complexities)
    max_complexity = max(func_complexities.values())
    
    return {
        "average_complexity": round(avg_complexity, 2),
        "max_complexity": float(max_complexity),
        "functions": func_complexities
    }


def detect_patterns(file_content: str) -> Dict[str, Any]:
    """
    Parses Python content and returns flags of advanced patterns.
    """
    try:
        tree = ast.parse(file_content)
    except SyntaxError:
        return {
            "has_oop": False, "has_async": False, "has_decorators": False,
            "has_try_except": False, "has_env_vars": False, "hardcoded_secrets": False,
            "decorators": []
        }

    visitor = PatternVisitor()
    visitor.visit(tree)

    return {
        "has_oop": visitor.has_oop,
        "has_async": visitor.has_async,
        "has_decorators": visitor.has_decorators,
        "has_try_except": visitor.has_try_except,
        "has_env_vars": visitor.has_env_vars,
        "hardcoded_secrets": visitor.hardcoded_secrets_found,
        "decorators": list(set(visitor.decorators_list))
    }


def detect_tutorial_fingerprint(file_content: str) -> Dict[str, Any]:
    """
    Analyzes Python code to check if it looks like a boilerplate/tutorial copy.
    Looks for standard strings, common hardcoded configs, or simple template classes.
    """
    tutorial_indicators = []
    
    # 1. Look for typical tutorial variables, URLs, or comments in text
    file_content_lower = file_content.lower()
    
    indicators = [
        "tutorial", "learn python", "todo list app", "weather forecasting app",
        "boilerplate", "starter template", "clone from", "create react app",
        "username = 'root'", "password = 'root'", "host = 'localhost'",
        "test_db", "localhost:8080", "127.0.0.1:8000/api", "dummy data",
        "mock data", "temp_pass", "dummy_user"
    ]
    
    for ind in indicators:
        if ind in file_content_lower:
            tutorial_indicators.append(ind)

    # 2. Check structure via AST
    try:
        tree = ast.parse(file_content)
        # Check if the class has a trivial implementation or very simple names
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                if node.name.lower() in ["todo", "task", "weather", "calculator", "student", "usercontroller", "authservice"]:
                    # Check if there are only very few basic methods
                    funcs = [n for n in node.body if isinstance(n, ast.FunctionDef)]
                    if len(funcs) <= 2:
                        tutorial_indicators.append(f"trivial_class_{node.name}")
    except Exception:
        pass

    is_tutorial = len(tutorial_indicators) >= 2
    
    return {
        "is_tutorial_copy": is_tutorial,
        "confidence": min(1.0, len(tutorial_indicators) * 0.3),
        "matched_fingerprints": tutorial_indicators
    }
