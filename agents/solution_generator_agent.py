"""
Solution Generator Agent
Generates reference solutions (code) for programming problems.
"""

import json
from typing import Dict, List, Any, Optional
from groq import Groq

from config import Config
from utils.prompts import SOLUTION_GENERATOR_SYSTEM_PROMPT, SOLUTION_GENERATOR_USER_PROMPT


class SolutionGeneratorAgent:
    """
    Generates reference solutions for programming problems
    
    Creates:
    - Working Python code solutions
    - Clean, well-documented code
    - Function/class implementations
    - Proper docstrings and comments
    - Best practices code
    """
    
    def __init__(self, api_key: Optional[str] = None):
        """
        Initialize the Solution Generator Agent
        
        Args:
            api_key: Optional Groq API key (uses Config if not provided)
        """
        Config.validate()
        
        self.client = Groq(api_key=api_key or Config.GROQ_API_KEY)
        self.model = Config.GROQ_MODEL_NAME
        self.max_tokens = Config.MAX_TOKENS
        self.temperature = Config.TEMPERATURE  # Lower for correctness
        
        self.debug = Config.DEBUG
        
        self._log("💻 SolutionGeneratorAgent initialized")
        self._log(f"   Model: {self.model}")
    
    def generate_solution(
        self, 
        problem: Dict[str, Any],
        problem_spec: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Generate a reference solution for a problem
        
        Args:
            problem: Generated problem from ProblemGeneratorAgent
            problem_spec: Original problem specification from planner
            
        Returns:
            Solution dictionary containing:
                - problem_number: Problem number
                - title: Problem title
                - code: Complete solution code
                - explanation: Brief explanation of the solution approach
                - complexity: Time/space complexity analysis
        """
        self._log("\n" + "=" * 70)
        self._log(f"💻 GENERATING SOLUTION FOR PROBLEM {problem['problem_number']}")
        self._log("=" * 70)
        self._log(f"   Title: {problem['title']}")
        self._log(f"   Difficulty: {problem['difficulty']}")
        
        # Build detailed context
        problem_context = {
            "title": problem["title"],
            "difficulty": problem["difficulty"],
            "points": problem["points"],
            "function_signature": problem["function_signature"],
            "examples": problem["examples"],
            "hints": problem.get("hints", []),
            "topic": problem_spec.get("topic", ""),
            "concepts": problem_spec.get("concepts", []),
            "requirements": problem_spec.get("requirements", []),
            "problem_type": problem_spec.get("problem_type", "function")
        }
        
        # Extract just the description from markdown (avoid full markdown)
        markdown_lines = problem["markdown"].split('\n')
        description_lines = []
        for line in markdown_lines:
            if line.strip() and not line.startswith('#') and not line.startswith('**'):
                description_lines.append(line)
            if len(description_lines) > 10:  # First 10 lines should have description
                break
        
        problem_context["description"] = '\n'.join(description_lines[:5])  # First 5 lines
        
        user_prompt = SOLUTION_GENERATOR_USER_PROMPT.format(
            problem=json.dumps(problem_context, indent=2),
            problem_spec=json.dumps({
                "requirements": problem_spec.get("requirements", []),
                "concepts": problem_spec.get("concepts", []),
                "problem_type": problem_spec.get("problem_type", "function"),
                "common_mistakes": problem_spec.get("common_mistakes", [])
            }, indent=2)
        )
        
        # Call LLM with retry
        self._log("\n   Generating solution with LLM...")
        max_retries = 2
        
        for attempt in range(max_retries):
            try:
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": SOLUTION_GENERATOR_SYSTEM_PROMPT},
                        {"role": "user", "content": user_prompt}
                    ],
                    temperature=self.temperature,
                    max_tokens=self.max_tokens
                )
                
                response_text = response.choices[0].message.content.strip()
                self._log(f"      LLM response received ({len(response_text)} chars)")
                
                if self.debug:
                    self._log(f"\n--- RAW LLM RESPONSE (Attempt {attempt + 1}) ---")
                    self._log(response_text[:500])
                    self._log("--- END RAW RESPONSE ---\n")
                
                # Parse response
                self._log("   Parsing generated solution...")
                solution = self._parse_response(response_text, problem)
                
                # Check if it's a real solution (not placeholder)
                if self._is_real_solution(solution):
                    # Validate
                    self._log("   Validating solution...")
                    solution = self._validate_solution(solution, problem)
                    
                    self._log("\n" + "=" * 70)
                    self._log("✅ SOLUTION GENERATION COMPLETE")
                    self._log(f"   Code length: {len(solution['code'])} chars")
                    self._log("=" * 70)
                    
                    return solution
                else:
                    self._log(f"      ⚠️  Got placeholder solution on attempt {attempt + 1}, retrying...")
                    
            except Exception as e:
                self._log(f"\n   ⚠️  Attempt {attempt + 1} failed: {e}")
                if attempt == max_retries - 1:
                    raise
        
        # All retries failed
        self._log("\n   ❌ All retry attempts failed, using fallback")
        return self._create_fallback_solution(problem)
    
    def _is_real_solution(self, solution: Dict[str, Any]) -> bool:
        """Check if solution is real (not placeholder)"""
        code = solution.get("code", "")
        
        # Check for placeholder indicators
        placeholder_indicators = [
            "TODO:",
            "pass",
            "placeholder",
            "not implemented",
            "implement this"
        ]
        
        code_lower = code.lower()
        
        # If code is very short, likely placeholder
        if len(code.strip()) < 50:
            return False
        
        # Check for placeholder text
        for indicator in placeholder_indicators:
            if indicator.lower() in code_lower:
                # Exception: "pass" is ok if there's substantial other code
                if indicator == "pass" and len(code.strip()) > 200:
                    continue
                return False
        
        # Check if explanation is generic
        explanation = solution.get("explanation", "").lower()
        if "placeholder" in explanation or "todo" in explanation:
            return False
        
        return True
    
    def generate_all_solutions(
        self,
        problems: List[Dict[str, Any]],
        assignment_plan: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """
        Generate solutions for all problems
        
        Args:
            problems: List of generated problems
            assignment_plan: Original assignment plan with specs
            
        Returns:
            List of generated solutions
        """
        self._log("\n" + "=" * 70)
        self._log("💻 GENERATING ALL SOLUTIONS")
        self._log("=" * 70)
        self._log(f"   Total solutions to generate: {len(problems)}")
        
        # Map problem specs by number
        problem_specs = {
            spec["problem_number"]: spec 
            for spec in assignment_plan.get("problems", [])
        }
        
        solutions = []
        
        for problem in problems:
            problem_num = problem["problem_number"]
            problem_spec = problem_specs.get(problem_num, {})
            
            try:
                solution = self.generate_solution(problem, problem_spec)
                solutions.append(solution)
                self._log(f"\n   ✅ Solution {problem_num} generated successfully")
                
            except Exception as e:
                self._log(f"\n   ❌ Failed to generate Solution {problem_num}: {e}")
                # Create fallback solution
                fallback = self._create_fallback_solution(problem)
                solutions.append(fallback)
        
        self._log("\n" + "=" * 70)
        self._log(f"✅ ALL SOLUTIONS GENERATED ({len(solutions)})")
        self._log("=" * 70)
        
        return solutions
    
    def _parse_response(
        self,
        response_text: str,
        problem: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Parse LLM response into solution dictionary"""
        
        # Clean response
        cleaned = response_text.strip()
        
        # Remove markdown code blocks
        if cleaned.startswith("```json"):
            cleaned = cleaned[7:]
        elif cleaned.startswith("```"):
            cleaned = cleaned[3:]
        
        if cleaned.endswith("```"):
            cleaned = cleaned[:-3]
        
        cleaned = cleaned.strip()
        
        # Try to extract JSON if there's surrounding text
        json_start = cleaned.find("{")
        json_end = cleaned.rfind("}") + 1
        
        if json_start != -1 and json_end > json_start:
            json_str = cleaned[json_start:json_end]
        else:
            json_str = cleaned
        
        try:
            solution = json.loads(json_str)
            
            # Ensure it has required fields
            if "code" not in solution or not solution["code"].strip():
                self._log("      ⚠️  Parsed JSON but 'code' field is empty")
                return self._create_fallback_solution(problem)
            
            return solution
            
        except json.JSONDecodeError as e:
            self._log(f"      ⚠️  JSON parse error: {e}")
            self._log(f"      Trying alternative parsing...")
            
            # Try alternative: Look for code blocks in markdown
            solution = self._extract_from_markdown(response_text, problem)
            if solution:
                return solution
            
            self._log(f"      Response preview: {cleaned[:300]}...")
            return self._create_fallback_solution(problem)
    
    def _extract_from_markdown(
        self, 
        response_text: str,
        problem: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """
        Try to extract solution from markdown-formatted response
        This handles cases where LLM doesn't return pure JSON
        """
        lines = response_text.split('\n')
        
        code_blocks = []
        in_code_block = False
        current_block = []
        
        for line in lines:
            if line.strip().startswith('```python') or line.strip().startswith('```'):
                if in_code_block:
                    # End of code block
                    code_blocks.append('\n'.join(current_block))
                    current_block = []
                    in_code_block = False
                else:
                    # Start of code block
                    in_code_block = True
            elif in_code_block:
                current_block.append(line)
        
        # If we found code blocks, use the longest one
        if code_blocks:
            longest_code = max(code_blocks, key=len)
            if len(longest_code.strip()) > 50:  # Substantial code
                return {
                    "problem_number": problem["problem_number"],
                    "title": problem["title"],
                    "code": longest_code.strip(),
                    "explanation": "Solution extracted from LLM response.",
                    "complexity": {
                        "time": "O(n)",
                        "space": "O(1)",
                        "notes": "Complexity not analyzed"
                    }
                }
        
        return None
    
    def _validate_solution(
        self,
        solution: Dict[str, Any],
        problem: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Validate and normalize generated solution"""
        
        # Ensure required fields
        validated = {
            "problem_number": problem["problem_number"],
            "title": problem["title"],
            "code": solution.get("code", self._create_fallback_code(problem)),
            "explanation": solution.get("explanation", "Reference solution for the problem."),
            "complexity": solution.get("complexity", {
                "time": "O(n)",
                "space": "O(1)",
                "notes": "Complexity analysis not provided"
            })
        }
        
        # Validate code is not empty
        if not validated["code"].strip():
            validated["code"] = self._create_fallback_code(problem)
        
        # Ensure complexity has required fields
        if not isinstance(validated["complexity"], dict):
            validated["complexity"] = {
                "time": "O(n)",
                "space": "O(1)",
                "notes": "Complexity analysis not provided"
            }
        
        complexity = validated["complexity"]
        if "time" not in complexity:
            complexity["time"] = "O(n)"
        if "space" not in complexity:
            complexity["space"] = "O(1)"
        if "notes" not in complexity:
            complexity["notes"] = ""
        
        return validated
    
    def _create_fallback_solution(self, problem: Dict[str, Any]) -> Dict[str, Any]:
        """Create a fallback solution if generation fails"""
        
        return {
            "problem_number": problem["problem_number"],
            "title": problem["title"],
            "code": self._create_fallback_code(problem),
            "explanation": "This is a placeholder solution. Please implement the correct logic.",
            "complexity": {
                "time": "O(n)",
                "space": "O(1)",
                "notes": "Complexity not analyzed"
            }
        }
    
    def _create_fallback_code(self, problem: Dict[str, Any]) -> str:
        """Create fallback code for a solution"""
        
        signature = problem.get("function_signature", "def solution():\n    pass")
        
        # Add basic docstring
        code_parts = [signature]
        
        # Insert docstring after function definition
        lines = signature.split('\n')
        if len(lines) > 0:
            func_line = lines[0]
            rest = '\n'.join(lines[1:]) if len(lines) > 1 else '    pass'
            
            code_parts = [
                func_line,
                '    """',
                f'    {problem["title"]}',
                '    ',
                '    TODO: Implement this function',
                '    """',
                rest
            ]
        
        return '\n'.join(code_parts)
    
    def print_solution(self, solution: Dict[str, Any]):
        """Pretty print generated solution"""
        
        print("\n" + "=" * 70)
        print(f"SOLUTION {solution['problem_number']}: {solution['title']}")
        print("=" * 70)
        
        print("\n" + "-" * 70)
        print("EXPLANATION:")
        print("-" * 70)
        print(solution['explanation'])
        
        print("\n" + "-" * 70)
        print("CODE:")
        print("-" * 70)
        print(solution['code'])
        
        print("\n" + "-" * 70)
        print("COMPLEXITY:")
        print("-" * 70)
        complexity = solution['complexity']
        print(f"Time Complexity: {complexity['time']}")
        print(f"Space Complexity: {complexity['space']}")
        if complexity.get('notes'):
            print(f"Notes: {complexity['notes']}")
        
        print("\n" + "=" * 70)
    
    def save_solutions(self, solutions: List[Dict[str, Any]], output_path: str):
        """Save generated solutions to JSON file"""
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(solutions, f, indent=2, ensure_ascii=False)
        
        self._log(f"   💾 Solutions saved: {output_path}")
    
    def load_solutions(self, input_path: str) -> List[Dict[str, Any]]:
        """Load solutions from JSON file"""
        
        with open(input_path, 'r', encoding='utf-8') as f:
            solutions = json.load(f)
        
        self._log(f"   📂 Solutions loaded: {input_path}")
        return solutions
    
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
        print("Usage: python solution_generator_agent.py <problems.json> <assignment_plan.json>")
        print("\nOr chain from previous agents:")
        print("  python learning_analyzer_agent.py notebook.ipynb")
        print("  python assignment_planner_agent.py notebook_content_map.json")
        print("  python problem_generator_agent.py notebook_assignment_plan.json notebook_content_map.json")
        print("  python solution_generator_agent.py notebook_problems.json notebook_assignment_plan.json")
        sys.exit(1)
    
    problems_path = sys.argv[1]
    assignment_plan_path = sys.argv[2]
    
    try:
        # Load problems
        with open(problems_path, 'r') as f:
            problems = json.load(f)
        print(f"✅ Loaded problems from: {problems_path}")
        
        # Load assignment plan
        with open(assignment_plan_path, 'r') as f:
            assignment_plan = json.load(f)
        print(f"✅ Loaded assignment plan from: {assignment_plan_path}")
        
        # Initialize generator
        generator = SolutionGeneratorAgent()
        
        # Enable debug to see what's happening
        generator.debug = True
        
        # Generate all solutions
        solutions = generator.generate_all_solutions(problems, assignment_plan)
        
        # Print first solution as sample
        if solutions:
            print("\n" + "=" * 70)
            print("SAMPLE OUTPUT (First Solution):")
            print("=" * 70)
            generator.print_solution(solutions[0])
        
        # Save results
        output_path = problems_path.replace("_problems.json", "_solutions.json")
        generator.save_solutions(solutions, output_path)
        
        print(f"\n✅ Generation complete!")
        print(f"   Generated {len(solutions)} solutions")
        print(f"   Solutions saved to: {output_path}")
        
    except FileNotFoundError as e:
        print(f"❌ Error: File not found - {e}")
        sys.exit(1)
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)