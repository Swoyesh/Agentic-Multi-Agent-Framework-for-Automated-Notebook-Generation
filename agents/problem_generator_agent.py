"""
Problem Generator Agent
Generates problem statements (markdown) for programming assignments.
"""

import json
from typing import Dict, List, Any, Optional
from groq import Groq

from config import Config
from utils.prompts import PROBLEM_GENERATOR_SYSTEM_PROMPT, PROBLEM_GENERATOR_USER_PROMPT


class ProblemGeneratorAgent:
    """
    Generates problem statements for programming assignments
    
    Creates:
    - Clear problem descriptions (markdown)
    - Instructions for students
    - Examples and hints
    - Expected input/output specifications
    - Function signatures
    """
    
    def __init__(self, api_key: Optional[str] = None):
        """
        Initialize the Problem Generator Agent
        
        Args:
            api_key: Optional Groq API key (uses Config if not provided)
        """
        Config.validate()
        
        self.client = Groq(api_key=api_key or Config.GROQ_API_KEY)
        self.model = Config.GROQ_MODEL_NAME
        self.max_tokens = Config.MAX_TOKENS
        self.temperature = Config.TEMPERATURE + 0.2  # Higher for creativity
        
        self.debug = Config.DEBUG
        
        self._log("📝 ProblemGeneratorAgent initialized")
        self._log(f"   Model: {self.model}")
    
    def generate_problem(
        self, 
        problem_spec: Dict[str, Any],
        content_map: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Generate a problem statement from specification
        
        Args:
            problem_spec: Problem specification from AssignmentPlannerAgent
            content_map: Original learning content map
            
        Returns:
            Generated problem dictionary containing:
                - problem_number: Problem number
                - title: Problem title
                - markdown: Full markdown problem statement
                - function_signature: Expected function/class signature
                - examples: List of example inputs/outputs
                - hints: List of hints for students
        """
        self._log("\n" + "=" * 70)
        self._log(f"📝 GENERATING PROBLEM {problem_spec['problem_number']}")
        self._log("=" * 70)
        self._log(f"   Title: {problem_spec['title']}")
        self._log(f"   Difficulty: {problem_spec['difficulty']}")
        self._log(f"   Points: {problem_spec['points']}")
        
        # Build prompt
        problem_spec_json = json.dumps(problem_spec, indent=2)
        content_context = self._extract_relevant_context(problem_spec, content_map)
        
        user_prompt = PROBLEM_GENERATOR_USER_PROMPT.format(
            problem_spec=problem_spec_json,
            content_context=content_context
        )
        
        # Call LLM
        self._log("\n   Generating problem statement with LLM...")
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": PROBLEM_GENERATOR_SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=self.temperature,
                max_tokens=self.max_tokens
            )
            
            response_text = response.choices[0].message.content.strip()
            self._log(f"      LLM response received ({len(response_text)} chars)")
            
            # Parse response
            self._log("   Parsing generated problem...")
            generated_problem = self._parse_response(response_text, problem_spec)
            
            # Validate
            self._log("   Validating problem statement...")
            generated_problem = self._validate_problem(generated_problem, problem_spec)
            
            self._log("\n" + "=" * 70)
            self._log("✅ PROBLEM GENERATION COMPLETE")
            self._log(f"   Markdown length: {len(generated_problem['markdown'])} chars")
            self._log(f"   Examples: {len(generated_problem['examples'])}")
            self._log("=" * 70)
            
            return generated_problem
            
        except Exception as e:
            self._log(f"\n   ❌ Error during generation: {e}")
            raise
    
    def generate_all_problems(
        self,
        assignment_plan: Dict[str, Any],
        content_map: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """
        Generate all problems for an assignment
        
        Args:
            assignment_plan: Complete assignment plan
            content_map: Original learning content map
            
        Returns:
            List of generated problems
        """
        self._log("\n" + "=" * 70)
        self._log("📝 GENERATING ALL PROBLEMS")
        self._log("=" * 70)
        
        problems = assignment_plan.get("problems", [])
        self._log(f"   Total problems to generate: {len(problems)}")
        
        generated_problems = []
        
        for problem_spec in problems:
            try:
                generated = self.generate_problem(problem_spec, content_map)
                generated_problems.append(generated)
                self._log(f"\n   ✅ Problem {problem_spec['problem_number']} generated successfully")
                
            except Exception as e:
                self._log(f"\n   ❌ Failed to generate Problem {problem_spec['problem_number']}: {e}")
                # Create fallback problem
                fallback = self._create_fallback_problem(problem_spec)
                generated_problems.append(fallback)
        
        self._log("\n" + "=" * 70)
        self._log(f"✅ ALL PROBLEMS GENERATED ({len(generated_problems)})")
        self._log("=" * 70)
        
        return generated_problems
    
    def _extract_relevant_context(
        self, 
        problem_spec: Dict[str, Any],
        content_map: Dict[str, Any]
    ) -> str:
        """Extract relevant context from content map for this problem"""
        
        context_parts = []
        
        # Add relevant topics
        topic = problem_spec.get("topic", "")
        if topic:
            context_parts.append(f"Main Topic: {topic}")
        
        # Add relevant concepts
        concepts = problem_spec.get("concepts", [])
        if concepts:
            context_parts.append(f"Key Concepts: {', '.join(concepts)}")
        
        # Add relevant examples from content map
        examples = content_map.get("examples", [])
        relevant_examples = []
        for ex in examples[:3]:  # Use first 3 examples
            if isinstance(ex, dict):
                desc = ex.get("description", "")
                code = ex.get("code", "")
                if desc or code:
                    relevant_examples.append(f"Example: {desc}\nCode: {code[:200]}")
        
        if relevant_examples:
            context_parts.append("Relevant Examples from Learning Material:\n" + "\n\n".join(relevant_examples))
        
        # Add learning objectives
        objectives = content_map.get("learning_objectives", [])
        if objectives:
            context_parts.append(f"Learning Objectives:\n" + "\n".join(f"- {obj}" for obj in objectives[:3]))
        
        return "\n\n".join(context_parts)
    
    def _parse_response(
        self, 
        response_text: str,
        problem_spec: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Parse LLM response into problem dictionary"""
        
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
            problem = json.loads(cleaned)
            return problem
            
        except json.JSONDecodeError as e:
            self._log(f"      ⚠️  JSON parse error: {e}")
            self._log(f"      Response preview: {cleaned[:300]}...")
            
            # Return fallback
            return self._create_fallback_problem(problem_spec)
    
    def _validate_problem(
        self,
        problem: Dict[str, Any],
        problem_spec: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Validate and normalize generated problem"""
        
        # Ensure required fields
        validated = {
            "problem_number": problem_spec["problem_number"],
            "title": problem.get("title", problem_spec["title"]),
            "difficulty": problem_spec["difficulty"],
            "points": problem_spec["points"],
            "topic": problem_spec["topic"],
            "markdown": problem.get("markdown", self._create_fallback_markdown(problem_spec)),
            "function_signature": problem.get("function_signature", "def solution():\n    pass"),
            "examples": problem.get("examples", []),
            "hints": problem.get("hints", problem_spec.get("hints", []))
        }
        
        # Validate markdown is not empty
        if not validated["markdown"].strip():
            validated["markdown"] = self._create_fallback_markdown(problem_spec)
        
        # Ensure function signature exists
        if not validated["function_signature"].strip():
            validated["function_signature"] = f"def problem_{validated['problem_number']}():\n    pass"
        
        # Validate examples
        if not isinstance(validated["examples"], list):
            validated["examples"] = []
        
        # Ensure at least 1 example
        if len(validated["examples"]) == 0:
            validated["examples"] = [{
                "input": "Sample input",
                "output": "Expected output",
                "explanation": "Explanation of this example"
            }]
        
        return validated
    
    def _create_fallback_problem(self, problem_spec: Dict[str, Any]) -> Dict[str, Any]:
        """Create a fallback problem if generation fails"""
        
        return {
            "problem_number": problem_spec["problem_number"],
            "title": problem_spec["title"],
            "difficulty": problem_spec["difficulty"],
            "points": problem_spec["points"],
            "topic": problem_spec["topic"],
            "markdown": self._create_fallback_markdown(problem_spec),
            "function_signature": f"def problem_{problem_spec['problem_number']}():\n    pass",
            "examples": [{
                "input": "Sample input",
                "output": "Expected output",
                "explanation": "Provide appropriate test cases"
            }],
            "hints": problem_spec.get("hints", [])
        }
    
    def _create_fallback_markdown(self, problem_spec: Dict[str, Any]) -> str:
        """Create fallback markdown for a problem"""
        
        markdown_parts = [
            f"## Problem {problem_spec['problem_number']}: {problem_spec['title']}\n",
            f"**Difficulty:** {problem_spec['difficulty'].capitalize()}  ",
            f"**Points:** {problem_spec['points']}  ",
            f"**Topic:** {problem_spec['topic']}\n",
            "### Description\n",
            f"Implement a solution for {problem_spec['title']}.\n",
            "### Requirements\n"
        ]
        
        requirements = problem_spec.get("requirements", [])
        if requirements:
            for req in requirements:
                markdown_parts.append(f"- {req}")
        else:
            markdown_parts.append("- Implement the required functionality")
        
        markdown_parts.append("\n### Examples\n")
        markdown_parts.append("**Example 1:**")
        markdown_parts.append("```")
        markdown_parts.append("Input: (provide input)")
        markdown_parts.append("Output: (expected output)")
        markdown_parts.append("```\n")
        
        hints = problem_spec.get("hints", [])
        if hints:
            markdown_parts.append("### Hints\n")
            for hint in hints:
                markdown_parts.append(f"- {hint}")
        
        return "\n".join(markdown_parts)
    
    def print_problem(self, problem: Dict[str, Any]):
        """Pretty print generated problem"""
        
        print("\n" + "=" * 70)
        print(f"PROBLEM {problem['problem_number']}: {problem['title']}")
        print("=" * 70)
        print(f"Difficulty: {problem['difficulty'].upper()} | Points: {problem['points']}")
        print(f"Topic: {problem['topic']}")
        print("\n" + "-" * 70)
        print("MARKDOWN STATEMENT:")
        print("-" * 70)
        print(problem['markdown'])
        print("\n" + "-" * 70)
        print("FUNCTION SIGNATURE:")
        print("-" * 70)
        print(problem['function_signature'])
        print("\n" + "-" * 70)
        print(f"EXAMPLES: {len(problem['examples'])}")
        print("-" * 70)
        for i, ex in enumerate(problem['examples'], 1):
            print(f"\nExample {i}:")
            print(f"  Input: {ex.get('input', 'N/A')}")
            print(f"  Output: {ex.get('output', 'N/A')}")
            if ex.get('explanation'):
                print(f"  Explanation: {ex['explanation']}")
        
        if problem.get('hints'):
            print("\n" + "-" * 70)
            print(f"HINTS: {len(problem['hints'])}")
            print("-" * 70)
            for i, hint in enumerate(problem['hints'], 1):
                print(f"{i}. {hint}")
        
        print("\n" + "=" * 70)
    
    def save_problems(self, problems: List[Dict[str, Any]], output_path: str):
        """Save generated problems to JSON file"""
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(problems, f, indent=2, ensure_ascii=False)
        
        self._log(f"   💾 Problems saved: {output_path}")
    
    def load_problems(self, input_path: str) -> List[Dict[str, Any]]:
        """Load problems from JSON file"""
        
        with open(input_path, 'r', encoding='utf-8') as f:
            problems = json.load(f)
        
        self._log(f"   📂 Problems loaded: {input_path}")
        return problems
    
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
        print("Usage: python problem_generator_agent.py <assignment_plan.json> <content_map.json>")
        print("\nOr chain from previous agents:")
        print("  python learning_analyzer_agent.py notebook.ipynb")
        print("  python assignment_planner_agent.py notebook_content_map.json")
        print("  python problem_generator_agent.py notebook_assignment_plan.json notebook_content_map.json")
        sys.exit(1)
    
    assignment_plan_path = sys.argv[1]
    content_map_path = sys.argv[2]
    
    try:
        # Load assignment plan
        with open(assignment_plan_path, 'r') as f:
            assignment_plan = json.load(f)
        print(f"✅ Loaded assignment plan from: {assignment_plan_path}")
        
        # Load content map
        with open(content_map_path, 'r') as f:
            content_map = json.load(f)
        print(f"✅ Loaded content map from: {content_map_path}")
        
        # Initialize generator
        generator = ProblemGeneratorAgent()
        
        # Generate all problems
        generated_problems = generator.generate_all_problems(assignment_plan, content_map)
        
        # Print first problem as sample
        if generated_problems:
            print("\n" + "=" * 70)
            print("SAMPLE OUTPUT (First Problem):")
            print("=" * 70)
            generator.print_problem(generated_problems[0])
        
        # Save results
        output_path = assignment_plan_path.replace("_assignment_plan.json", "_problems.json")
        generator.save_problems(generated_problems, output_path)
        
        print(f"\n✅ Generation complete!")
        print(f"   Generated {len(generated_problems)} problems")
        print(f"   Problems saved to: {output_path}")
        
    except FileNotFoundError as e:
        print(f"❌ Error: File not found - {e}")
        sys.exit(1)
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)