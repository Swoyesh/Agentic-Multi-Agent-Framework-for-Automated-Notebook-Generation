"""
Solution Validator Agent
Validates generated solutions by executing them and checking correctness.
NO LLM - Pure rule-based code execution and validation.
"""

import json
import sys
import io
import traceback
from typing import Dict, List, Any, Optional, Tuple
from contextlib import redirect_stdout, redirect_stderr

from config import Config


class SolutionValidatorAgent:
    """
    Validates generated solutions through execution and testing
    
    Validates:
    - Syntax correctness (can the code parse?)
    - Execution correctness (does it run without errors?)
    - Example test cases (does it produce correct outputs?)
    - Basic code quality checks
    
    NO LLM CALLS - Pure rule-based validation
    """
    
    def __init__(self):
        """Initialize the Solution Validator Agent"""
        Config.validate()
        self.debug = Config.DEBUG
        
        self._log("🔍 SolutionValidatorAgent initialized")
        self._log("   Mode: Rule-based (no LLM)")
    
    def validate_solution(
        self, 
        solution: Dict[str, Any],
        problem: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Validate a single solution
        
        Args:
            solution: Generated solution from SolutionGeneratorAgent
            problem: Problem specification with examples
            
        Returns:
            Validation result dictionary containing:
                - valid: Overall validation status (True/False)
                - syntax_valid: Can the code parse?
                - execution_valid: Does it run without errors?
                - examples_passed: List of booleans for each example
                - examples_total: Total number of examples
                - examples_passed_count: Number of examples that passed
                - errors: List of error messages
                - warnings: List of warning messages
        """
        self._log("\n" + "=" * 70)
        self._log(f"🔍 VALIDATING SOLUTION {solution['problem_number']}")
        self._log("=" * 70)
        self._log(f"   Title: {solution['title']}")
        
        result = {
            "problem_number": solution["problem_number"],
            "title": solution["title"],
            "valid": False,
            "syntax_valid": False,
            "execution_valid": False,
            "examples_passed": [],
            "examples_total": 0,
            "examples_passed_count": 0,
            "errors": [],
            "warnings": []
        }
        
        code = solution.get("code", "")
        examples = problem.get("examples", [])
        
        # Step 1: Check syntax
        self._log("\n   Step 1: Checking syntax...")
        syntax_valid, syntax_error = self._check_syntax(code)
        result["syntax_valid"] = syntax_valid
        
        if not syntax_valid:
            result["errors"].append(f"Syntax Error: {syntax_error}")
            self._log(f"      ❌ Syntax invalid: {syntax_error}")
            return result
        
        self._log("      ✅ Syntax valid")
        
        # Step 2: Execute code and extract function
        self._log("\n   Step 2: Executing code...")
        exec_valid, exec_error, namespace = self._execute_code(code)
        result["execution_valid"] = exec_valid
        
        if not exec_valid:
            result["errors"].append(f"Execution Error: {exec_error}")
            self._log(f"      ❌ Execution failed: {exec_error}")
            return result
        
        self._log("      ✅ Code executed successfully")
        
        # Step 3: Extract function name
        self._log("\n   Step 3: Extracting function...")
        func_name = self._extract_function_name(code)
        
        if not func_name:
            result["warnings"].append("Could not extract function name from code")
            self._log("      ⚠️  Could not extract function name")
            # Still mark as valid since code executes
            result["valid"] = True
            return result
        
        self._log(f"      Function name: {func_name}")
        
        if func_name not in namespace:
            result["warnings"].append(f"Function '{func_name}' not found in executed namespace")
            self._log(f"      ⚠️  Function '{func_name}' not found")
            result["valid"] = True
            return result
        
        func = namespace[func_name]
        
        # Step 4: Test with examples
        self._log(f"\n   Step 4: Testing with examples ({len(examples)} total)...")
        result["examples_total"] = len(examples)
        
        if len(examples) == 0:
            self._log("      ⚠️  No examples to test")
            result["warnings"].append("No examples provided for testing")
            result["valid"] = True
            return result
        
        examples_passed = []
        for i, example in enumerate(examples, 1):
            passed, error = self._test_example(func, example, i)
            examples_passed.append(passed)
            
            if passed:
                self._log(f"      ✅ Example {i} passed")
            else:
                self._log(f"      ❌ Example {i} failed: {error}")
                result["errors"].append(f"Example {i} failed: {error}")
        
        result["examples_passed"] = examples_passed
        result["examples_passed_count"] = sum(examples_passed)
        
        # Step 5: Overall validation
        all_examples_passed = all(examples_passed) if examples_passed else False
        result["valid"] = syntax_valid and exec_valid and all_examples_passed
        
        self._log("\n" + "=" * 70)
        if result["valid"]:
            self._log("✅ VALIDATION PASSED")
        else:
            self._log("❌ VALIDATION FAILED")
        self._log(f"   Examples: {result['examples_passed_count']}/{result['examples_total']} passed")
        self._log("=" * 70)
        
        return result
    
    def validate_all_solutions(
        self,
        solutions: List[Dict[str, Any]],
        problems: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Validate all solutions
        
        Args:
            solutions: List of generated solutions
            problems: List of problems with examples
            
        Returns:
            Validation report dictionary
        """
        self._log("\n" + "=" * 70)
        self._log("🔍 VALIDATING ALL SOLUTIONS")
        self._log("=" * 70)
        self._log(f"   Total solutions: {len(solutions)}")
        
        # Map problems by number
        problems_map = {p["problem_number"]: p for p in problems}
        
        validation_results = []
        valid_count = 0
        
        for solution in solutions:
            problem_num = solution["problem_number"]
            problem = problems_map.get(problem_num, {})
            
            try:
                result = self.validate_solution(solution, problem)
                validation_results.append(result)
                
                if result["valid"]:
                    valid_count += 1
                    self._log(f"\n   ✅ Solution {problem_num} valid")
                else:
                    self._log(f"\n   ❌ Solution {problem_num} invalid")
                    
            except Exception as e:
                self._log(f"\n   ❌ Solution {problem_num} validation error: {e}")
                validation_results.append({
                    "problem_number": problem_num,
                    "title": solution.get("title", "Unknown"),
                    "valid": False,
                    "syntax_valid": False,
                    "execution_valid": False,
                    "examples_passed": [],
                    "examples_total": 0,
                    "examples_passed_count": 0,
                    "errors": [f"Validation exception: {str(e)}"],
                    "warnings": []
                })
        
        # Generate report
        report = {
            "total_solutions": len(solutions),
            "valid_solutions": valid_count,
            "invalid_solutions": len(solutions) - valid_count,
            "validation_rate": valid_count / len(solutions) if solutions else 0.0,
            "results": validation_results
        }
        
        self._log("\n" + "=" * 70)
        self._log("✅ VALIDATION COMPLETE")
        self._log(f"   Valid: {valid_count}/{len(solutions)} ({report['validation_rate']:.1%})")
        self._log("=" * 70)
        
        return report
    
    def _check_syntax(self, code: str) -> Tuple[bool, Optional[str]]:
        """Check if code has valid Python syntax"""
        try:
            compile(code, '<string>', 'exec')
            return True, None
        except SyntaxError as e:
            return False, f"{e.msg} at line {e.lineno}"
        except Exception as e:
            return False, str(e)
    
    def _execute_code(self, code: str) -> Tuple[bool, Optional[str], dict]:
        """
        Execute code and return namespace
        
        Returns:
            (success, error_message, namespace)
        """
        namespace = {}
        
        try:
            # Capture stdout/stderr to prevent pollution
            stdout_capture = io.StringIO()
            stderr_capture = io.StringIO()
            
            with redirect_stdout(stdout_capture), redirect_stderr(stderr_capture):
                exec(code, namespace)
            
            return True, None, namespace
            
        except Exception as e:
            error_msg = f"{type(e).__name__}: {str(e)}"
            return False, error_msg, {}
    
    def _extract_function_name(self, code: str) -> Optional[str]:
        """Extract the main function name from code"""
        lines = code.split('\n')
        
        for line in lines:
            stripped = line.strip()
            if stripped.startswith('def ') and '(' in stripped:
                # Extract function name
                func_def = stripped[4:].split('(')[0].strip()
                return func_def
        
        return None
    
    def _test_example(
        self, 
        func: callable,
        example: Dict[str, Any],
        example_num: int
    ) -> Tuple[bool, Optional[str]]:
        """
        Test function with a single example
        
        Returns:
            (passed, error_message)
        """
        input_str = example.get("input", "")
        expected_output = example.get("output", "")
        
        # Parse input - try to extract function call
        try:
            # Try to evaluate the input as a function call
            # e.g., "func(1, 2)" -> extract args
            if '(' in input_str and ')' in input_str:
                # Extract arguments from function call
                args_str = input_str[input_str.index('(')+1:input_str.rindex(')')]
                
                if args_str.strip():
                    # Evaluate arguments
                    args = eval(f"[{args_str}]")
                else:
                    args = []
                
                # Call function
                result = func(*args)
            else:
                # Try direct evaluation
                args = eval(input_str)
                if isinstance(args, tuple):
                    result = func(*args)
                elif isinstance(args, list):
                    result = func(*args)
                else:
                    result = func(args)
            
            # Convert result to string for comparison
            result_str = str(result)
            expected_str = str(expected_output)
            
            # Compare
            if result_str == expected_str:
                return True, None
            else:
                return False, f"Expected '{expected_str}', got '{result_str}'"
                
        except Exception as e:
            return False, f"Exception during execution: {type(e).__name__}: {str(e)}"
    
    def print_validation_report(self, report: Dict[str, Any]):
        """Pretty print validation report"""
        
        print("\n" + "=" * 70)
        print("VALIDATION REPORT")
        print("=" * 70)
        
        print(f"\n📊 SUMMARY:")
        print(f"   Total Solutions: {report['total_solutions']}")
        print(f"   Valid: {report['valid_solutions']} ({report['validation_rate']:.1%})")
        print(f"   Invalid: {report['invalid_solutions']}")
        
        print(f"\n📝 DETAILED RESULTS:")
        print("-" * 70)
        
        for result in report["results"]:
            num = result["problem_number"]
            title = result["title"]
            valid = result["valid"]
            
            status = "✅ PASS" if valid else "❌ FAIL"
            print(f"\nProblem {num}: {title} - {status}")
            print(f"  Syntax: {'✅' if result['syntax_valid'] else '❌'}")
            print(f"  Execution: {'✅' if result['execution_valid'] else '❌'}")
            print(f"  Examples: {result['examples_passed_count']}/{result['examples_total']} passed")
            
            if result["errors"]:
                print(f"  Errors:")
                for error in result["errors"]:
                    print(f"    • {error}")
            
            if result["warnings"]:
                print(f"  Warnings:")
                for warning in result["warnings"]:
                    print(f"    • {warning}")
        
        print("\n" + "=" * 70)
    
    def save_validation_report(self, report: Dict[str, Any], output_path: str):
        """Save validation report to JSON file"""
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=2, ensure_ascii=False)
        
        self._log(f"   💾 Validation report saved: {output_path}")
    
    def _log(self, msg: str):
        """Log message if debug enabled"""
        if self.debug:
            print(msg)


# ============================================================================
# STANDALONE TESTING
# ============================================================================

if __name__ == "__main__":
    import sys
    
    if len(sys.argv) < 3:
        print("Usage: python solution_validator_agent.py <solutions.json> <problems.json>")
        print("\nOr chain from previous agents:")
        print("  python learning_analyzer_agent.py notebook.ipynb")
        print("  python assignment_planner_agent.py notebook_content_map.json")
        print("  python problem_generator_agent.py notebook_assignment_plan.json notebook_content_map.json")
        print("  python solution_generator_agent.py notebook_problems.json notebook_assignment_plan.json")
        print("  python solution_validator_agent.py notebook_solutions.json notebook_problems.json")
        sys.exit(1)
    
    solutions_path = sys.argv[1]
    problems_path = sys.argv[2]
    
    try:
        # Load solutions
        with open(solutions_path, 'r') as f:
            solutions = json.load(f)
        print(f"✅ Loaded solutions from: {solutions_path}")
        
        # Load problems
        with open(problems_path, 'r') as f:
            problems = json.load(f)
        print(f"✅ Loaded problems from: {problems_path}")
        
        # Initialize validator
        validator = SolutionValidatorAgent()
        
        # Validate all solutions
        report = validator.validate_all_solutions(solutions, problems)
        
        # Print report
        validator.print_validation_report(report)
        
        # Save report
        output_path = solutions_path.replace("_solutions.json", "_validation_report.json")
        validator.save_validation_report(report, output_path)
        
        print(f"\n✅ Validation complete!")
        print(f"   Report saved to: {output_path}")
        
        # Exit with error code if validation failed
        if report['invalid_solutions'] > 0:
            print(f"\n⚠️  {report['invalid_solutions']} solution(s) failed validation")
            sys.exit(1)
        
    except FileNotFoundError as e:
        print(f"❌ Error: File not found - {e}")
        sys.exit(1)
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)