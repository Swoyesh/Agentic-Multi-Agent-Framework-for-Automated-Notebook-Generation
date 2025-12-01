"""
Enhanced Test Planner Agent
Creates comprehensive test strategies for programming problems.
Plans test categories, edge cases, and difficulty progression.
"""

import json
from typing import Dict, List, Any, Optional
from groq import Groq

from config import Config
from utils.prompts import ENHANCED_TEST_PLANNER_SYSTEM_PROMPT, ENHANCED_TEST_PLANNER_USER_PROMPT


class EnhancedTestPlannerAgent:
    """
    Plans comprehensive test strategies for programming problems
    
    Creates test strategies that include:
    - Test categories (basic, edge cases, stress tests, etc.)
    - Difficulty progression (easy → hard)
    - Coverage of all concepts
    - Common mistake detection
    - Input/output specifications
    - Visible vs hidden test distribution
    
    This agent creates the STRATEGY, not the actual test code.
    TestGeneratorAgent will use this strategy to generate actual tests.
    """
    
    def __init__(self, api_key: Optional[str] = None):
        """
        Initialize the Enhanced Test Planner Agent
        
        Args:
            api_key: Optional Groq API key (uses Config if not provided)
        """
        Config.validate()
        
        self.client = Groq(api_key=api_key or Config.GROQ_API_KEY)
        self.model = Config.GROQ_MODEL_NAME
        self.max_tokens = Config.MAX_TOKENS
        self.temperature = Config.TEMPERATURE + 0.1
        
        self.debug = Config.DEBUG
        
        self._log("🎯 EnhancedTestPlannerAgent initialized")
        self._log(f"   Model: {self.model}")
    
    def plan_tests(
        self,
        problem: Dict[str, Any],
        problem_spec: Dict[str, Any],
        solution: Dict[str, Any],
        content_map: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Create a comprehensive test strategy for a problem
        
        Args:
            problem: Generated problem with examples
            problem_spec: Original problem specification
            solution: Reference solution
            content_map: Learning content map
            
        Returns:
            Test strategy dictionary containing:
                - problem_number: Problem number
                - total_tests: Total number of tests to generate
                - visible_tests: Number of visible tests
                - hidden_tests: Number of hidden tests
                - test_categories: List of test category specifications
                - concept_coverage: Which concepts each category tests
                - difficulty_progression: How difficulty increases
                - edge_cases: Specific edge cases to test
                - common_mistakes: Mistakes to catch
        """
        self._log("\n" + "=" * 70)
        self._log(f"🎯 PLANNING TESTS FOR PROBLEM {problem['problem_number']}")
        self._log("=" * 70)
        self._log(f"   Title: {problem['title']}")
        self._log(f"   Difficulty: {problem['difficulty']}")
        
        # Build context
        context = self._build_context(problem, problem_spec, solution, content_map)
        
        # Build prompt
        user_prompt = ENHANCED_TEST_PLANNER_USER_PROMPT.format(
            problem_context=json.dumps(context, indent=2)
        )
        
        # Call LLM
        self._log("\n   Generating test strategy with LLM...")
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": ENHANCED_TEST_PLANNER_SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=self.temperature,
                max_tokens=self.max_tokens
            )
            
            response_text = response.choices[0].message.content.strip()
            self._log(f"      LLM response received ({len(response_text)} chars)")
            
            # Parse response
            self._log("   Parsing test strategy...")
            test_strategy = self._parse_response(response_text, problem)
            
            # Validate and enhance
            self._log("   Validating test strategy...")
            test_strategy = self._validate_strategy(test_strategy, problem, problem_spec)
            
            self._log("\n" + "=" * 70)
            self._log("✅ TEST PLANNING COMPLETE")
            self._log(f"   Total tests: {test_strategy['total_tests']}")
            self._log(f"   Visible: {test_strategy['visible_tests']}, Hidden: {test_strategy['hidden_tests']}")
            self._log(f"   Categories: {len(test_strategy['test_categories'])}")
            self._log("=" * 70)
            
            return test_strategy
            
        except Exception as e:
            self._log(f"\n   ❌ Error during planning: {e}")
            raise
    
    def plan_all_tests(
        self,
        problems: List[Dict[str, Any]],
        assignment_plan: Dict[str, Any],
        solutions: List[Dict[str, Any]],
        content_map: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """
        Create test strategies for all problems
        
        Args:
            problems: List of generated problems
            assignment_plan: Original assignment plan
            solutions: List of reference solutions
            content_map: Learning content map
            
        Returns:
            List of test strategies
        """
        self._log("\n" + "=" * 70)
        self._log("🎯 PLANNING TESTS FOR ALL PROBLEMS")
        self._log("=" * 70)
        self._log(f"   Total problems: {len(problems)}")
        
        # Map by problem number
        problem_specs = {spec["problem_number"]: spec for spec in assignment_plan.get("problems", [])}
        solutions_map = {sol["problem_number"]: sol for sol in solutions}
        
        test_strategies = []
        
        for problem in problems:
            problem_num = problem["problem_number"]
            problem_spec = problem_specs.get(problem_num, {})
            solution = solutions_map.get(problem_num, {})
            
            try:
                strategy = self.plan_tests(problem, problem_spec, solution, content_map)
                test_strategies.append(strategy)
                self._log(f"\n   ✅ Strategy {problem_num} created successfully")
                
            except Exception as e:
                self._log(f"\n   ❌ Failed to create strategy {problem_num}: {e}")
                # Create fallback strategy
                fallback = self._create_fallback_strategy(problem, problem_spec)
                test_strategies.append(fallback)
        
        self._log("\n" + "=" * 70)
        self._log(f"✅ ALL TEST STRATEGIES CREATED ({len(test_strategies)})")
        self._log("=" * 70)
        
        return test_strategies
    
    def _build_context(
        self,
        problem: Dict[str, Any],
        problem_spec: Dict[str, Any],
        solution: Dict[str, Any],
        content_map: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Build context for test planning"""
        
        return {
            "problem_number": problem["problem_number"],
            "title": problem["title"],
            "difficulty": problem["difficulty"],
            "points": problem["points"],
            "topic": problem_spec.get("topic", ""),
            "concepts": problem_spec.get("concepts", []),
            "problem_type": problem_spec.get("problem_type", "function"),
            "requirements": problem_spec.get("requirements", []),
            "expected_input": problem_spec.get("expected_input", ""),
            "expected_output": problem_spec.get("expected_output", ""),
            "common_mistakes": problem_spec.get("common_mistakes", []),
            "test_cases_needed": problem_spec.get("test_cases_needed", 5),
            "examples": problem.get("examples", []),
            "function_signature": problem.get("function_signature", ""),
            "solution_explanation": solution.get("explanation", ""),
            "learning_objectives": content_map.get("learning_objectives", [])
        }
    
    def _parse_response(
        self,
        response_text: str,
        problem: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Parse LLM response into test strategy"""
        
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
        
        # Extract JSON
        start = cleaned.find("{")
        end = cleaned.rfind("}") + 1
        
        if start != -1 and end > start:
            cleaned = cleaned[start:end]
        
        try:
            strategy = json.loads(cleaned)
            return strategy
            
        except json.JSONDecodeError as e:
            self._log(f"      ⚠️  JSON parse error: {e}")
            self._log(f"      Response preview: {cleaned[:300]}...")
            
            # Return fallback
            return self._create_fallback_strategy(problem, {})
    
    def _validate_strategy(
        self,
        strategy: Dict[str, Any],
        problem: Dict[str, Any],
        problem_spec: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Validate and normalize test strategy"""
        
        # Ensure required fields
        validated = {
            "problem_number": problem["problem_number"],
            "title": problem["title"],
            "total_tests": strategy.get("total_tests", 8),
            "visible_tests": strategy.get("visible_tests", 3),
            "hidden_tests": strategy.get("hidden_tests", 5),
            "test_categories": strategy.get("test_categories", []),
            "concept_coverage": strategy.get("concept_coverage", {}),
            "difficulty_progression": strategy.get("difficulty_progression", []),
            "edge_cases": strategy.get("edge_cases", []),
            "common_mistakes": strategy.get("common_mistakes", problem_spec.get("common_mistakes", []))
        }
        
        # Validate test counts
        if validated["total_tests"] < 5:
            validated["total_tests"] = 5
        elif validated["total_tests"] > 15:
            validated["total_tests"] = 15
        
        if validated["visible_tests"] < 2:
            validated["visible_tests"] = 2
        
        if validated["hidden_tests"] < 3:
            validated["hidden_tests"] = 3
        
        # Ensure visible + hidden = total
        if validated["visible_tests"] + validated["hidden_tests"] != validated["total_tests"]:
            validated["hidden_tests"] = validated["total_tests"] - validated["visible_tests"]
        
        # Ensure test_categories exist
        if not validated["test_categories"]:
            validated["test_categories"] = self._create_default_categories(problem, problem_spec)
        
        # Validate each category
        validated_categories = []
        for category in validated["test_categories"]:
            validated_cat = self._validate_category(category)
            validated_categories.append(validated_cat)
        
        validated["test_categories"] = validated_categories
        
        return validated
    
    def _validate_category(self, category: Dict[str, Any]) -> Dict[str, Any]:
        """Validate individual test category"""
        
        return {
            "category_name": category.get("category_name", "Basic Tests"),
            "description": category.get("description", "Basic functionality tests"),
            "num_tests": max(1, category.get("num_tests", 2)),
            "visibility": category.get("visibility", "visible"),
            "difficulty": category.get("difficulty", "easy"),
            "concepts_tested": category.get("concepts_tested", []),
            "test_specifications": category.get("test_specifications", [])
        }
    
    def _create_default_categories(
        self,
        problem: Dict[str, Any],
        problem_spec: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Create default test categories"""
        
        difficulty = problem.get("difficulty", "medium")
        
        categories = [
            {
                "category_name": "Basic Functionality",
                "description": "Tests basic functionality with simple inputs",
                "num_tests": 2,
                "visibility": "visible",
                "difficulty": "easy",
                "concepts_tested": ["basic operation"],
                "test_specifications": [
                    {"input_type": "simple", "expected_behavior": "correct output"}
                ]
            },
            {
                "category_name": "Edge Cases",
                "description": "Tests boundary conditions and edge cases",
                "num_tests": 2,
                "visibility": "hidden",
                "difficulty": "medium",
                "concepts_tested": ["edge case handling"],
                "test_specifications": [
                    {"input_type": "empty/null", "expected_behavior": "proper handling"},
                    {"input_type": "boundary values", "expected_behavior": "correct output"}
                ]
            },
            {
                "category_name": "Complex Cases",
                "description": "Tests with more complex scenarios",
                "num_tests": 2,
                "visibility": "hidden",
                "difficulty": "hard",
                "concepts_tested": problem_spec.get("concepts", []),
                "test_specifications": [
                    {"input_type": "complex", "expected_behavior": "correct output"}
                ]
            }
        ]
        
        return categories
    
    def _create_fallback_strategy(
        self,
        problem: Dict[str, Any],
        problem_spec: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Create fallback strategy if generation fails"""
        
        total_tests = problem_spec.get("test_cases_needed", 8)
        visible = min(3, total_tests // 2)
        hidden = total_tests - visible
        
        return {
            "problem_number": problem["problem_number"],
            "title": problem["title"],
            "total_tests": total_tests,
            "visible_tests": visible,
            "hidden_tests": hidden,
            "test_categories": self._create_default_categories(problem, problem_spec),
            "concept_coverage": {},
            "difficulty_progression": ["easy", "medium", "hard"],
            "edge_cases": ["empty input", "null values", "boundary conditions"],
            "common_mistakes": problem_spec.get("common_mistakes", [])
        }
    
    def print_test_strategy(self, strategy: Dict[str, Any]):
        """Pretty print test strategy"""
        
        print("\n" + "=" * 70)
        print(f"TEST STRATEGY - PROBLEM {strategy['problem_number']}: {strategy['title']}")
        print("=" * 70)
        
        print(f"\n📊 OVERVIEW:")
        print(f"   Total Tests: {strategy['total_tests']}")
        print(f"   Visible: {strategy['visible_tests']} | Hidden: {strategy['hidden_tests']}")
        
        print(f"\n📝 TEST CATEGORIES ({len(strategy['test_categories'])}):")
        print("-" * 70)
        
        for i, category in enumerate(strategy["test_categories"], 1):
            print(f"\n  {i}. {category['category_name']}")
            print(f"     Description: {category['description']}")
            print(f"     Tests: {category['num_tests']}")
            print(f"     Visibility: {category['visibility']}")
            print(f"     Difficulty: {category['difficulty']}")
            
            if category.get("concepts_tested"):
                print(f"     Concepts: {', '.join(category['concepts_tested'])}")
            
            if category.get("test_specifications"):
                print(f"     Specifications:")
                for spec in category["test_specifications"][:2]:
                    input_type = spec.get("input_type", "N/A")
                    behavior = spec.get("expected_behavior", "N/A")
                    print(f"       • Input: {input_type} → Expected: {behavior}")
        
        if strategy.get("edge_cases"):
            print(f"\n⚠️  EDGE CASES TO TEST:")
            for edge in strategy["edge_cases"]:
                print(f"   • {edge}")
        
        if strategy.get("common_mistakes"):
            print(f"\n🐛 COMMON MISTAKES TO CATCH:")
            for mistake in strategy["common_mistakes"]:
                print(f"   • {mistake}")
        
        if strategy.get("difficulty_progression"):
            print(f"\n📈 DIFFICULTY PROGRESSION:")
            print(f"   {' → '.join(strategy['difficulty_progression'])}")
        
        print("\n" + "=" * 70)
    
    def save_test_strategies(self, strategies: List[Dict[str, Any]], output_path: str):
        """Save test strategies to JSON file"""
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(strategies, f, indent=2, ensure_ascii=False)
        
        self._log(f"   💾 Test strategies saved: {output_path}")
    
    def load_test_strategies(self, input_path: str) -> List[Dict[str, Any]]:
        """Load test strategies from JSON file"""
        
        with open(input_path, 'r', encoding='utf-8') as f:
            strategies = json.load(f)
        
        self._log(f"   📂 Test strategies loaded: {input_path}")
        return strategies
    
    def _log(self, msg: str):
        """Log message if debug enabled"""
        if self.debug:
            print(msg)


# ============================================================================
# STANDALONE TESTING
# ============================================================================

if __name__ == "__main__":
    import sys
    
    if len(sys.argv) < 5:
        print("Usage: python enhanced_test_planner_agent.py <problems.json> <assignment_plan.json> <solutions.json> <content_map.json>")
        print("\nOr chain from previous agents:")
        print("  python learning_analyzer_agent.py notebook.ipynb")
        print("  python assignment_planner_agent.py notebook_content_map.json")
        print("  python problem_generator_agent.py notebook_assignment_plan.json notebook_content_map.json")
        print("  python solution_generator_agent.py notebook_problems.json notebook_assignment_plan.json")
        print("  python solution_validator_agent.py notebook_solutions.json notebook_problems.json")
        print("  python enhanced_test_planner_agent.py notebook_problems.json notebook_assignment_plan.json notebook_solutions.json notebook_content_map.json")
        sys.exit(1)
    
    problems_path = sys.argv[1]
    assignment_plan_path = sys.argv[2]
    solutions_path = sys.argv[3]
    content_map_path = sys.argv[4]
    
    try:
        # Load all inputs
        with open(problems_path, 'r') as f:
            problems = json.load(f)
        print(f"✅ Loaded problems from: {problems_path}")
        
        with open(assignment_plan_path, 'r') as f:
            assignment_plan = json.load(f)
        print(f"✅ Loaded assignment plan from: {assignment_plan_path}")
        
        with open(solutions_path, 'r') as f:
            solutions = json.load(f)
        print(f"✅ Loaded solutions from: {solutions_path}")
        
        with open(content_map_path, 'r') as f:
            content_map = json.load(f)
        print(f"✅ Loaded content map from: {content_map_path}")
        
        # Initialize planner
        planner = EnhancedTestPlannerAgent()
        
        # Plan tests for all problems
        test_strategies = planner.plan_all_tests(problems, assignment_plan, solutions, content_map)
        
        # Print first strategy as sample
        if test_strategies:
            print("\n" + "=" * 70)
            print("SAMPLE OUTPUT (First Strategy):")
            print("=" * 70)
            planner.print_test_strategy(test_strategies[0])
        
        # Save results
        output_path = problems_path.replace("_problems.json", "_test_strategies.json")
        planner.save_test_strategies(test_strategies, output_path)
        
        print(f"\n✅ Planning complete!")
        print(f"   Created {len(test_strategies)} test strategies")
        print(f"   Strategies saved to: {output_path}")
        
    except FileNotFoundError as e:
        print(f"❌ Error: File not found - {e}")
        sys.exit(1)
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)