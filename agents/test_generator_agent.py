"""
Test Generator Agent - Generates test code directly from solution code
Single-step approach without test planner (optimized for learning notebooks)
"""

import re
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass
from groq import Groq
import traceback

from config import Config
from utils.prompts import (
    TEST_GENERATOR_SYSTEM_PROMPT,
    TEST_GENERATOR_DIRECT_PROMPT
)


@dataclass
class TestQualityMetrics:
    """Metrics for evaluating test quality"""
    total_tests: int
    visible_tests: int
    hidden_tests: int
    has_violations: bool
    syntax_valid: bool
    has_hidden_markers: bool
    coverage_score: float
    
    def is_acceptable(self, min_visible: int = 1, min_hidden: int = 1) -> bool:
        """Check if test quality meets minimum standards"""
        return (
            self.syntax_valid and
            not self.has_violations and
            self.total_tests >= (min_visible + min_hidden) and
            self.visible_tests >= min_visible and
            self.hidden_tests >= min_hidden and
            self.has_hidden_markers
        )
    
    def quality_score(self) -> float:
        """Calculate overall quality score"""
        if self.has_violations or not self.syntax_valid:
            return 0.0
        
        score = 0.0
        score += min(self.visible_tests / 2, 1.0) * 0.3
        score += min(self.hidden_tests / 3, 1.0) * 0.3
        score += (1.0 if self.has_hidden_markers else 0.0) * 0.2
        score += self.coverage_score * 0.2
        
        return score


class TestGeneratorAgent:
    """
    Generates test code directly from solution code (single-step process)
    
    Can optionally accept enhanced test strategy for learning notebooks
    """
    
    def __init__(self, api_key: Optional[str] = None):
        """Initialize the test generator agent"""
        Config.validate()
        
        generator_config = Config.get_groq_config()
        self.client = Groq(api_key=api_key or generator_config["api_key"])
        self.model = generator_config["model"]
        self.max_tokens = generator_config["max_tokens"]
        self.temperature = generator_config["temperature"]
        
        self.debug = Config.DEBUG
        self.min_visible_tests = Config.MIN_VISIBLE_TESTS
        self.min_hidden_tests = Config.MIN_HIDDEN_TESTS
        self.max_retries = Config.MAX_TEST_RETRIES
        
        self._log(f"🧪 TestGeneratorAgent initialized")
        self._log(f"   Model: {self.model}")
        self._log(f"   Direct generation (no planner)")
    
    def generate_tests(
        self, 
        notebook_data: Dict[str, Any], 
        analysis_results: List[Dict[str, Any]],
        test_strategy: Optional[Dict[str, Any]] = None  
    ) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
        """
        Generate test cases for notebook
        
        Args:
            notebook_data: Notebook dictionary
            analysis_results: Cell analysis results
            test_strategy: Optional enhanced test strategy from EnhancedTestPlannerAgent
            
        Returns:
            (updated_notebook, test_analysis)
        """
        print(analysis_results)
        self._log("\n🧪 Starting test generation...")
        if test_strategy:
            self._log("   → Using enhanced test strategy (learning notebook mode)")
        else:
            self._log("   → Using direct generation (semi-ready notebook mode)")
        
        cells = notebook_data.get("cells", [])
        updated_cells, test_analysis = self._generate_tests_informed(
            cells, 
            analysis_results,
            notebook_data.get("metadata", {}),
            test_strategy  
        )
        
        updated_notebook = notebook_data.copy()
        updated_notebook["cells"] = updated_cells
        
        return updated_notebook, test_analysis
    
    def _generate_tests_informed(
        self, 
        cells: List[Dict[str, Any]], 
        analysis_results: List[Dict[str, Any]],
        notebook_metadata: Dict[str, Any],
        test_strategy: Optional[Dict[str, Any]] = None  # NEW
    ) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        """Generate tests using analysis results"""
        
        self._log("\n" + "=" * 70)
        self._log("🧪 TEST GENERATION")
        self._log("=" * 70)

        analysis_by_index = {
            int(item["cell_index"]): item 
            for item in analysis_results 
            if "cell_index" in item
        }
        
        updated_cells = []
        test_cell_analysis = []
        processed_solutions = set()
        
        stats = {
            "tests_created": 0, 
            "solutions_processed": 0,
            "tests_failed": 0,
            "skipped_no_code": 0,
            "total_retries": 0
        }

        for original_index, cell in enumerate(cells):
            if original_index in processed_solutions:
                continue
            
            analysis = analysis_by_index.get(original_index, {})
            cell_purpose = analysis.get("purpose", "")
            
            is_solution = self._is_solution_cell(cell, cell_purpose)
            
            if is_solution:
                self._log(f"\n{'─'*70}")
                self._log(f"📍 SOLUTION at index {original_index}")

                solution_code = self._extract_solution_code(cell.get("source", ""))
                if not solution_code:
                    solution_code = self._get_cell_source_str(cell)

                if not solution_code or not solution_code.strip():
                    self._log("   ⚠️  No code")
                    updated_cells.append(cell)
                    stats["skipped_no_code"] += 1
                    continue
                
                if self._is_placeholder_only(solution_code):
                    self._log(f"   ⚠️  Only placeholders")
                    updated_cells.append(cell)
                    stats["skipped_no_code"] += 1
                    continue
                
                self._log(f"   ✓ Solution: {len(solution_code)} chars")
                stats["solutions_processed"] += 1

                context = self._get_problem_context(cells, original_index)
                solution_type = self._detect_solution_type(solution_code)
                self._log(f"   → Type: {solution_type}")
                
                # Get strategy for this cell if available
                cell_strategy = None
                if test_strategy and original_index in test_strategy:
                    cell_strategy = test_strategy[original_index]
                    self._log(f"   → Enhanced strategy available")
                
                # Generate tests
                self._log(f"   🔧 Generating tests...")
                test_result = self._generate_tests_with_quality_check(
                    solution_code, 
                    context, 
                    analysis,
                    solution_type,
                    cell_strategy  
                )
                
                updated_cells.append(cell)
                
                if test_result["success"]:
                    test_code = test_result["test_code"]
                    quality = test_result["quality"]
                    retries = test_result["retries"]
                    
                    stats["total_retries"] += retries
                    
                    self._log(f"   ✅ Tests: {quality.total_tests} "
                             f"({quality.visible_tests}V + {quality.hidden_tests}H)")
                    self._log(f"      Quality: {quality.quality_score():.2f}")
                    
                    grade_id = self._generate_grade_id(cell, original_index)
                    test_cell = self._create_test_cell(test_code, grade_id)
                    updated_cells.append(test_cell)
                    
                    test_cell_index = len(updated_cells) - 1
                    
                    test_analysis_entry = {
                        "cell_index": test_cell_index,
                        "cell_type": "code",
                        "purpose": "tests",
                        "grade_type": "autograded",
                        "points": self._estimate_points(quality, analysis, cell_strategy),
                        "is_locked": True,
                        "hidden": None,
                        "reasoning": f"Tests for solution at {original_index}"
                    }
                    test_cell_analysis.append(test_analysis_entry)
                    
                    stats["tests_created"] += 1
                else:
                    self._log(f"   ❌ Failed")
                    stats["tests_failed"] += 1
                
                processed_solutions.add(original_index)
            else:
                updated_cells.append(cell)

        self._log(f"\n{'='*70}")
        self._log("GENERATION COMPLETE")
        self._log(f"   Solutions: {stats['solutions_processed']}")
        self._log(f"   Tests created: {stats['tests_created']}")
        self._log(f"   Tests failed: {stats['tests_failed']}")
        self._log(f"{'='*70}\n")

        return updated_cells, test_cell_analysis
    
    def _generate_tests_with_quality_check(
        self,
        solution_code: str,
        context: str,
        analysis: Dict[str, Any],
        solution_type: str,
        test_strategy: Optional[Dict[str, Any]] = None  # NEW
    ) -> Dict[str, Any]:
        """Generate tests with quality validation"""
        
        best_test_code = None
        best_quality = None
        best_score = 0.0
        
        for attempt in range(self.max_retries):
            self._log(f"      → Attempt {attempt + 1}/{self.max_retries}")
            
            test_code = self._generate_tests(
                solution_code, 
                context,
                solution_type,
                test_strategy,  # NEW: Pass strategy
                retry_count=attempt
            )
            
            if not test_code:
                continue
            
            quality = self._evaluate_test_quality(test_code, solution_code)
            score = quality.quality_score()
            
            self._log(f"         Score: {score:.2f}")
            
            if quality.is_acceptable(self.min_visible_tests, self.min_hidden_tests):
                self._log(f"         ✓ Acceptable")
                return {
                    "success": True,
                    "test_code": test_code,
                    "quality": quality,
                    "retries": attempt
                }
            
            if score > best_score:
                best_test_code = test_code
                best_quality = quality
                best_score = score
        
        if best_test_code and best_score > Config.MIN_TEST_QUALITY_SCORE:
            self._log(f"         → Using best attempt (score: {best_score:.2f})")
            return {
                "success": True,
                "test_code": best_test_code,
                "quality": best_quality,
                "retries": self.max_retries
            }
        
        return {
            "success": False,
            "test_code": None,
            "quality": None,
            "retries": self.max_retries,
            "error": "Quality threshold not met"
        }
    
    def _generate_tests(
        self,
        solution_code: str,
        context: str,
        solution_type: str,
        test_strategy: Optional[Dict[str, Any]] = None,  # NEW
        retry_count: int = 0
    ) -> Optional[str]:
        """
        Generate test code
        
        If test_strategy provided: Enhanced generation with pedagogical context
        If no strategy: Direct generation
        """
        
        temperature = self.temperature if retry_count == 0 else max(0.1, self.temperature - 0.1)
        
        # Build prompt based on whether strategy is available
        if test_strategy:
            user_prompt = self._build_enhanced_prompt(
                solution_code,
                context,
                solution_type,
                test_strategy
            )
        else:
            user_prompt = self._build_direct_prompt(
                solution_code,
                context,
                solution_type
            )
        
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": TEST_GENERATOR_SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt}
                ],
                max_tokens=self.max_tokens,
                temperature=temperature,
            )

            test_code = response.choices[0].message.content
            test_code = self._clean_test_code(test_code)
            
            if "### BEGIN HIDDEN TESTS" not in test_code:
                test_code = self._add_hidden_markers(test_code)

            return test_code

        except Exception as e:
            self._log(f"         ❌ Generation error: {e}")
            return None
    
    def _build_enhanced_prompt(
    self,
    solution_code: str,
    context: str,
    solution_type: str,
    test_strategy: Dict[str, Any]
) -> str:
        """Build prompt with test strategy - emphasizes accessible variables."""
        
        context_section = f"""PROBLEM CONTEXT:
    {context[:600]}
    """ if context else ""
        
        # Extract from strategy
        testing_strategy = test_strategy.get("testing_strategy", "Test student function directly with valid data")
        test_categories = test_strategy.get("test_categories", [])
        test_data_reqs = test_strategy.get("test_data_requirements", {})
        critical_reminders = test_strategy.get("critical_reminders", [])
        
        # Build test data section
        data_section = ""
        if test_data_reqs:
            data_example = test_data_reqs.get("example", "")
            data_section = f"""
    TEST DATA REQUIREMENTS:
    - Type: {test_data_reqs.get('data_type', 'Not specified')}
    - Minimum size: {test_data_reqs.get('minimum_size', 'Not specified')}
    - Example: {data_example}
    """
        
        # Build accessible variables section
        accessible_vars = []
        for cat in test_categories:
            for spec in cat.get('test_specifications', []):
                vars_list = spec.get('accessible_variables', [])
                accessible_vars.extend(vars_list)
        
        accessible_section = ""
        if accessible_vars:
            accessible_section = f"""
    ACCESSIBLE VARIABLES (What you CAN test):
    {chr(10).join(f"✅ {var}" for var in set(accessible_vars))}
    
    INACCESSIBLE (What you CANNOT test):
    ❌ Variables defined inside functions
    ❌ Reference implementation functions
    """
        
        # Build reminders section
        reminders_section = ""
        if critical_reminders:
            reminders_section = f"""
    🚨 CRITICAL REMINDERS:
    {chr(10).join(f"{i+1}. {reminder}" for i, reminder in enumerate(critical_reminders))}
    """
        
        prompt = f"""{context_section}
    SOLUTION CODE:
    ```python
    {solution_code}
    ```
    
    SOLUTION TYPE: {solution_type}
    
    TESTING STRATEGY:
    {testing_strategy}
    {data_section}
    {accessible_section}
    TEST PLAN:
    {chr(10).join(f"• {cat['category_name']} ({cat['visibility']}): {cat['description']}" for cat in test_categories)}
    {reminders_section}
    
    EXECUTION CHECKLIST:
    □ Visible test uses ONLY function name or global variable from solution
    □ Visible test creates valid test data if needed
    □ Hidden tests call STUDENT'S function (not reference)
    □ No testing of internal function variables
    □ All test data matches requirements
    □ Total assertions: 3-5 maximum
    
    Generate test code following the patterns from system prompt."""
        
        return prompt
    
    
    def _build_direct_prompt(
        self,
        solution_code: str,
        context: str,
        solution_type: str
    ) -> str:
        """Build direct prompt without strategy - emphasizes correct patterns."""
        
        context_section = f"""PROBLEM CONTEXT:
    {context[:600]}
    """ if context else ""
        
        # Use triple-quoted string without f-string to avoid escaping issues
        pattern_examples = """
    ═══════════════════════════════════════════════════════════════════════════
    PATTERN TO FOLLOW:
    ═══════════════════════════════════════════════════════════════════════════
    
    1. **VISIBLE TEST (1-2 lines):**
       ```python
       # Create valid test data if function needs it
       test_data = create_valid_data()
       assert function_name(test_data) is not None
       ```
       - Use ONLY function name from solution
       - Create test data matching function requirements
       - Single existence check
    
    2. **HIDDEN TESTS (2-3 assertions):**
       ```python
       ### BEGIN HIDDEN TESTS
       # Test student's function (NOT reference)
       result = function_name(test_data)
       
       # Check structure
       assert result is not None
       assert 'key' in result  # if dict
       
       # Check values
       assert result['key'] is not None
       ### END HIDDEN TESTS
       ```
       - Call STUDENT'S function
       - Test return values
       - Verify correctness
    
    ═══════════════════════════════════════════════════════════════════════════
    🚨 CRITICAL MISTAKES TO AVOID:
    ═══════════════════════════════════════════════════════════════════════════
    
    ❌ MISTAKE 1: Testing internal variables
    ```python
    def func():
        x = 5  # Internal - NOT accessible
        return x
    
    assert x == 5  # 💥 ERROR! x doesn't exist outside function
    ```
    
    ✅ CORRECT:
    ```python
    assert func() == 5  # ✓ Test return value
    ```
    
    ❌ MISTAKE 2: Calling reference function
    ```python
    ### BEGIN HIDDEN TESTS
    def func_ref():
        return 5
    
    assert func_ref() == 5  # ❌ Testing reference, not student!
    ### END HIDDEN TESTS
    ```
    
    ✅ CORRECT:
    ```python
    ### BEGIN HIDDEN TESTS
    assert func() == 5  # ✓ Test student's function
    ### END HIDDEN TESTS
    ```
    
    ❌ MISTAKE 3: Invalid test data
    ```python
    # Function needs DataFrame with 12+ rows
    import pandas as pd
    test_df = pd.DataFrame({'Value': [1, 2, 3]})  # ❌ Too small!
    ```
    
    ✅ CORRECT:
    ```python
    import pandas as pd
    test_df = pd.DataFrame({'Value': list(range(1, 13))})  # ✓ Valid size
    ```
    
    ═══════════════════════════════════════════════════════════════════════════
    EXECUTION CHECKLIST:
    ═══════════════════════════════════════════════════════════════════════════
    
    Before generating, verify:
    □ I will test ONLY function names or global variables from solution
    □ I will NOT test variables inside functions
    □ I will call STUDENT'S function (not reference)
    □ I will create VALID test data
    □ I will include data creation code if needed
    □ Total assertions: 3-5 maximum
    """
        
        prompt = f"""{context_section}
    SOLUTION CODE:
    ```python
    {solution_code}
    ```
    
    SOLUTION TYPE: {solution_type}
    
    Generate test code using these MANDATORY patterns:
    
    {pattern_examples}
    
    Generate test code now following these patterns exactly."""
        
        return prompt
    
    # ========================================================================
    # HELPER METHODS
    # ========================================================================
    
    def _detect_solution_type(self, solution_code: str) -> str:
        """Detect solution type"""
        if re.search(r'^\s*def\s+\w+\s*\(', solution_code, re.MULTILINE):
            return "function"
        if re.search(r'^\s*class\s+\w+', solution_code, re.MULTILINE):
            return "class"
        if re.search(r'^\s*\w+\s*=\s*', solution_code, re.MULTILINE):
            return "variable"
        return "script"
    
    def _is_solution_cell(self, cell: Dict[str, Any], purpose: str) -> bool:
        """Check if cell is a solution cell"""
        is_solution_by_analysis = purpose == "solution"
        is_solution_by_markers = self._has_solution_markers(cell)
        is_solution_by_implementation = self._has_real_implementation(cell)
        
        return (
            is_solution_by_analysis or 
            is_solution_by_markers or
            (cell.get("cell_type") == "code" and is_solution_by_implementation)
        )
    
    def _evaluate_test_quality(self, test_code: str, solution_code: str) -> TestQualityMetrics:
        """Evaluate test quality"""
        assertions = re.findall(r'^\s*assert\s+', test_code, re.MULTILINE)
        total_tests = len(assertions)
        
        has_hidden_markers = '### BEGIN HIDDEN TESTS' in test_code
        
        if has_hidden_markers:
            parts = test_code.split('### BEGIN HIDDEN TESTS')
            visible_part = parts[0]
            hidden_part = parts[1] if len(parts) > 1 else ""
            visible_tests = len(re.findall(r'^\s*assert\s+', visible_part, re.MULTILINE))
            hidden_tests = len(re.findall(r'^\s*assert\s+', hidden_part, re.MULTILINE))
        else:
            visible_tests = total_tests
            hidden_tests = 0
        
        has_try_except = 'try:' in test_code or 'except' in test_code
        has_imports = bool(re.search(r'^\s*(?:import|from)\s+', test_code, re.MULTILINE))
        has_violations = has_try_except or has_imports
        
        syntax_valid = self._check_syntax(test_code)
        coverage_score = min(total_tests / 3, 1.0)
        
        return TestQualityMetrics(
            total_tests=total_tests,
            visible_tests=visible_tests,
            hidden_tests=hidden_tests,
            has_violations=has_violations,
            syntax_valid=syntax_valid,
            has_hidden_markers=has_hidden_markers,
            coverage_score=coverage_score
        )
    
    def _check_syntax(self, code: str) -> bool:
        """Check if code has valid syntax"""
        try:
            compile(code, '<string>', 'exec')
            return True
        except SyntaxError:
            return False
    
    def _clean_test_code(self, code: str) -> str:
        """Clean test code"""
        code = re.sub(r"^```python\s*\n", "", code)
        code = re.sub(r"^```\s*\n", "", code)
        code = re.sub(r"\n```\s*$", "", code)
        lines = code.split("\n")
        cleaned = [line for line in lines if not line.strip().startswith(('import ', 'from '))]
        return "\n".join(cleaned).strip()
    
    def _add_hidden_markers(self, test_code: str) -> str:
        """Add hidden test markers"""
        lines = test_code.strip().split("\n")
        if len(lines) < 3:
            return f"{test_code}\n\n### BEGIN HIDDEN TESTS\nassert True\n### END HIDDEN TESTS"
        split = max(1, len(lines) // 3)  # First 1/3 visible
        visible = "\n".join(lines[:split])
        hidden = "\n".join(lines[split:])
        return f"{visible}\n\n### BEGIN HIDDEN TESTS\n{hidden}\n### END HIDDEN TESTS"
    
    def _estimate_points(
        self, 
        quality: TestQualityMetrics, 
        analysis: Dict[str, Any],
        test_strategy: Optional[Dict[str, Any]] = None  # NEW
    ) -> int:
        """Estimate points based on quality"""
        base_points = 2 if quality.quality_score() >= 0.7 else 1
        
        # Adjust based on strategy if provided
        if test_strategy:
            difficulty = test_strategy.get("estimated_difficulty", "medium")
            if difficulty == "hard":
                base_points += 1
            elif difficulty == "easy" and base_points > 1:
                base_points -= 1
        
        return base_points
    
    def _generate_grade_id(self, cell: Dict[str, Any], index: int) -> str:
        """Generate grade ID"""
        source = self._get_cell_source_str(cell)
        match = re.search(r"def\s+(\w+)|class\s+(\w+)|^(\w+)\s*=", source, re.MULTILINE)
        if match:
            name = match.group(1) or match.group(2) or match.group(3)
            return f"test_{name}_{index}"
        return f"test_cell_{index}"
    
    def _create_test_cell(self, test_code: str, grade_id: str) -> Dict[str, Any]:
        """Create test cell with metadata"""
        return {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {
                "nbgrader": {
                    "cell_type": "code",
                    "grade": True,
                    "grade_id": grade_id,
                    "locked": True,
                    "points": 1,
                    "schema_version": 3,
                    "solution": False,
                    "task": False,
                }
            },
            "outputs": [],
            "source": test_code
        }
    
    def _has_solution_markers(self, cell: Dict[str, Any]) -> bool:
        """Check if cell has solution markers"""
        source = self._get_cell_source_str(cell)
        return bool(re.search(r'###?\s*BEGIN SOLUTION', source, re.IGNORECASE))
    
    def _has_real_implementation(self, cell: Dict[str, Any]) -> bool:
        """Check if cell has real implementation"""
        source = self._get_cell_source_str(cell)
        if not source.strip():
            return False
        has_def = bool(re.search(r'^\s*def\s+\w+\s*\(', source, re.MULTILINE))
        has_class = bool(re.search(r'^\s*class\s+\w+', source, re.MULTILINE))
        if not (has_def or has_class):
            return False
        has_logic = any([
            re.search(r'\bif\b', source),
            re.search(r'\bfor\b', source),
            re.search(r'\breturn\b', source),
            len(source.split('\n')) > 5
        ])
        is_only_placeholder = source.strip() in ['# YOUR CODE HERE', 'pass', 'raise NotImplementedError()']
        return has_logic and not is_only_placeholder
    
    def _is_placeholder_only(self, source: str) -> bool:
        """Check if source is only placeholder"""
        clean = source.strip()
        lines = [line.strip() for line in clean.split('\n') if line.strip()]
        non_placeholder = [l for l in lines if not (l.startswith('#') or l == 'pass' or l.startswith('raise NotImplementedError'))]
        return len(non_placeholder) == 0
    
    def _extract_solution_code(self, source: Any) -> Optional[str]:
        """Extract solution code from markers"""
        if isinstance(source, list):
            source = "".join(source)
        patterns = [
            r"###?\s*BEGIN SOLUTION\s*\n(.*?)\n\s*###?\s*END SOLUTION",
            r"#\s*BEGIN SOLUTION\s*\n(.*?)\n\s*#\s*END SOLUTION",
        ]
        for pattern in patterns:
            match = re.search(pattern, source, re.DOTALL | re.IGNORECASE)
            if match:
                solution = match.group(1).strip()
                solution = re.sub(r"#\s*YOUR CODE HERE\s*\n?", "", solution, flags=re.IGNORECASE)
                solution = re.sub(r"raise NotImplementedError\(\)\s*\n?", "", solution)
                return solution.strip()
        return None
    
    # def run_tests_and_generate_report(solution_code: str, test_code: str) -> dict:
    #     """
    #     Executes generated tests against the solution and creates a report.
        
    #     Args:
    #         solution_code (str): The solution code as string.
    #         test_code (str): The generated test code as string.
    
    #     Returns:
    #         dict: Test report containing pass/fail results for each assertion.
    #     """
    #     report = {
    #         "total_tests": 0,
    #         "passed": 0,
    #         "failed": 0,
    #         "failures": []
    #     }
    
    #     # Combine solution + tests into a single exec context
    #     exec_globals = {}
    
    #     try:
    #         # Execute solution code first
    #         exec(solution_code, exec_globals)
    #     except Exception as e:
    #         report["error"] = f"Solution code execution failed: {e}"
    #         return report
    
    #     # Split visible and hidden tests
    #     visible_tests, hidden_tests = test_code.split('### BEGIN HIDDEN TESTS')[0], ""
    #     if '### END HIDDEN TESTS' in test_code:
    #         hidden_tests = test_code.split('### BEGIN HIDDEN TESTS')[1].split('### END HIDDEN TESTS')[0]
    #     else:
    #         hidden_tests = test_code.split('### BEGIN HIDDEN TESTS')[1] if '### BEGIN HIDDEN TESTS' in test_code else ""
    
    #     all_tests = visible_tests + "\n" + hidden_tests
    
    #     # Split into individual assertions
    #     test_lines = [line.strip() for line in all_tests.strip().split('\n') if line.strip().startswith('assert')]
    #     report["total_tests"] = len(test_lines)
    
    #     for i, line in enumerate(test_lines, 1):
    #         try:
    #             exec(line, exec_globals)
    #             report["passed"] += 1
    #         except AssertionError:
    #             report["failed"] += 1
    #             report["failures"].append({
    #                 "test_number": i,
    #                 "line": line,
    #                 "error": "Assertion failed"
    #             })
    #         except Exception as e:
    #             report["failed"] += 1
    #             report["failures"].append({
    #                 "test_number": i,
    #                 "line": line,
    #                 "error": f"Execution error: {traceback.format_exc()}"
    #             })
    
    #     return report
    
    def _get_problem_context(self, cells: List[Dict[str, Any]], solution_index: int) -> str:
        """Get problem context from markdown"""
        context_parts = []
        for i in range(max(0, solution_index - 5), solution_index):
            if i < len(cells) and cells[i].get("cell_type") == "markdown":
                source = cells[i].get("source", "")
                text = "".join(source) if isinstance(source, list) else source
                text = re.sub(r"!\[.*?\]\(.*?\)", "", text)
                context_parts.append(text)
        return "\n\n".join(context_parts)
    
    def _get_cell_source_str(self, cell: Dict[str, Any]) -> str:
        """Get cell source as string"""
        source = cell.get("source", "")
        return "".join(source) if isinstance(source, list) else str(source)
    
    def _log(self, msg: str):
        """Log if debug enabled"""
        if self.debug:
            print(msg)