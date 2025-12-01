import os
from typing import Optional
from dotenv import load_dotenv

load_dotenv()

class Config:
    """
    Global configuration for the NBGrader agentic system
    """

    # --- LLM Config (Groq for Metadata) ---
    GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
    GROQ_MODEL_NAME = "llama-3.3-70b-versatile"  # For metadata generation
    MAX_TOKENS = 4000
    TEMPERATURE = 0.2

    # --- LLM Config (OpenAI for Test Generation) ---
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
    # Use GPT-4 for better code understanding (Supervisor's recommendation)
    OPENAI_MODEL_NAME = os.getenv("OPENAI_MODEL", "gpt-4-turbo")  # or "gpt-4", "gpt-4o"
    OPENAI_MAX_TOKENS = 4096
    OPENAI_TEMPERATURE = 0.2
    
    # For test planning (can be same or different model)
    OPENAI_PLANNER_MODEL = os.getenv("OPENAI_PLANNER_MODEL", "gpt-4-turbo")
    OPENAI_PLANNER_TEMPERATURE = 0.3  # Slightly higher for creative planning

    # --- NBGrader Metadata Defaults ---
    NBGRADER_VERSION = 3  # Schema version (not software version)
    DEFAULT_POINTS = 1

    # --- Test Generation Settings ---
    MIN_VISIBLE_TESTS = 1
    MIN_HIDDEN_TESTS = 1
    MAX_TEST_RETRIES = 3
    
    # Test quality thresholds
    MIN_TEST_QUALITY_SCORE = 0.5
    ENABLE_TEST_VALIDATION = True

    # --- Cell Types ---
    SOLUTION_CELL = "solution"
    TEST_CELL = "tests"
    READ_ONLY_CELL = "readonly"
    STUDENT_ANSWER_CELL = "student_answer"

    # --- Grade Types ---
    AUTO_GRADE = "autograded"
    MANUAL_GRADE = "manual"

    # --- Project Paths ---
    ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
    INPUT_DIR = os.path.join(ROOT_DIR, "../data/input")
    OUTPUT_DIR = os.path.join(ROOT_DIR, "../data/output")
    TEST_DIR = os.path.join(ROOT_DIR, "../tests")

    # --- Validation ---
    ENABLE_STRICT_VALIDATION = True
    
    # --- Debug ---
    DEBUG = os.getenv("DEBUG", "false").lower() == "true"

    # ========================================================================
    # NOTEBOOK CLASSIFICATION CONFIGURATION
    # ========================================================================
    
    # Classification thresholds
    PROBLEM_STATEMENT_KEYWORDS = [
        "problem", "question", "exercise", "task", "assignment",
        "write a function", "implement", "create a function",
        "complete the following", "fill in"
    ]

    SOLUTION_MARKER_PATTERNS = [
        r"###?\s*BEGIN\s+SOLUTION",
        r"#\s*BEGIN\s+SOLUTION",
        r"###?\s*YOUR\s+CODE\s+HERE",
        r"raise\s+NotImplementedError"
    ]

    # Thresholds for classification
    MIN_PROBLEMS_FOR_SEMI_READY = 1  # At least 1 problem statement
    MIN_SOLUTION_MARKERS = 1  # At least 1 solution marker
    MAX_TEACHING_RATIO = 0.7  # If >70% is teaching content → learning

    # Markdown indicators for learning content
    TEACHING_KEYWORDS = [
        "introduction", "overview", "learning objectives", "in this lesson",
        "we will learn", "let's explore", "for example", "consider",
        "note that", "remember", "important:", "explanation",
        "this demonstrates", "as you can see", "tutorial"
    ]

    # Code cell indicators
    EXAMPLE_CODE_INDICATORS = [
        "# Example:", "# Demonstration:", "# Let's try:",
        "# Here's how", "# Sample output"
    ]

    # Debug classification (can be controlled separately from general DEBUG)
    DEBUG_CLASSIFICATION = os.getenv("DEBUG_CLASSIFICATION", "true").lower() == "true"

    # ========================================================================
    # FORMATTER CONFIGURATION
    # ========================================================================
    
    # Formatting options
    ENABLE_SOLUTION_MARKERS = True
    ENABLE_PLACEHOLDERS = True
    ENABLE_TEST_MARKERS = True
    ENABLE_CODE_CLEANING = True
    ENABLE_MARKDOWN_STANDARDIZATION = True

    # Solution marker format
    SOLUTION_MARKER_BEGIN = "### BEGIN SOLUTION"
    SOLUTION_MARKER_END = "### END SOLUTION"

    # Test marker format
    TEST_MARKER_BEGIN = "### BEGIN HIDDEN TESTS"
    TEST_MARKER_END = "### END HIDDEN TESTS"

    # Placeholder format
    PLACEHOLDER_COMMENT = "# YOUR CODE HERE"
    PLACEHOLDER_RAISE = "raise NotImplementedError()"

    # Code formatting
    MAX_CONSECUTIVE_BLANK_LINES = 2
    INDENT_SIZE = 4

    @classmethod
    def validate(cls):
        """Validate required configuration"""
        errors = []
        
        if not cls.GROQ_API_KEY:
            errors.append("GROQ_API_KEY is missing (required for metadata generation)")
        
        if not cls.OPENAI_API_KEY:
            errors.append("OPENAI_API_KEY is missing (required for test generation)")
        
        # Validate thresholds
        if cls.MIN_VISIBLE_TESTS < 1:
            errors.append("MIN_VISIBLE_TESTS must be at least 1")
        
        if cls.MIN_HIDDEN_TESTS < 1:
            errors.append("MIN_HIDDEN_TESTS must be at least 1")
        
        if cls.MAX_CONSECUTIVE_BLANK_LINES < 0:
            errors.append("MAX_CONSECUTIVE_BLANK_LINES cannot be negative")
        
        if cls.INDENT_SIZE not in [2, 4, 8]:
            errors.append("INDENT_SIZE must be 2, 4, or 8")
        
        if cls.NBGRADER_VERSION != 3:
            errors.append("Only NBGrader schema version 3 is supported")
        
        if errors:
            raise ValueError("Configuration errors:\n  - " + "\n  - ".join(errors))
        
        return True
    
    @classmethod
    def get_groq_config(cls) -> dict:
        """Get Groq configuration for metadata generation"""
        return {
            "api_key": cls.GROQ_API_KEY,
            "model": cls.GROQ_MODEL_NAME,
            "max_tokens": cls.MAX_TOKENS,
            "temperature": cls.TEMPERATURE
        }
    
    @classmethod
    def get_openai_config(cls) -> dict:
        """Get OpenAI configuration for test generation"""
        return {
            "api_key": cls.OPENAI_API_KEY,
            "model": cls.OPENAI_MODEL_NAME,
            "max_tokens": cls.OPENAI_MAX_TOKENS,
            "temperature": cls.OPENAI_TEMPERATURE
        }
    
    @classmethod
    def get_planner_config(cls) -> dict:
        """Get OpenAI configuration for test planning"""
        return {
            "api_key": cls.OPENAI_API_KEY,
            "model": cls.OPENAI_PLANNER_MODEL,
            "max_tokens": cls.OPENAI_MAX_TOKENS,
            "temperature": cls.OPENAI_PLANNER_TEMPERATURE
        }