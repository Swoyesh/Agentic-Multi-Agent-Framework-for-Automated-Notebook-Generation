"""
Assignment Planner Agent
Designs programming assignments based on learning content analysis.
"""

import json
from typing import Dict, List, Any, Optional
from groq import Groq

from config import Config
from utils.prompts import ASSIGNMENT_PLANNER_SYSTEM_PROMPT, ASSIGNMENT_PLANNER_USER_PROMPT


class AssignmentPlannerAgent:
    """
    Plans programming assignments based on learning content
    
    Creates:
    - Problem specifications
    - Difficulty progression
    - Point allocation
    - Topic coverage
    - Problem dependencies
    """
    
    def __init__(self, api_key: Optional[str] = None):
        """
        Initialize the Assignment Planner Agent
        
        Args:
            api_key: Optional Groq API key (uses Config if not provided)
        """
        Config.validate()
        
        self.client = Groq(api_key=api_key or Config.GROQ_API_KEY)
        self.model = Config.GROQ_MODEL_NAME
        self.max_tokens = Config.MAX_TOKENS
        self.temperature = Config.TEMPERATURE + 0.1  # Slightly higher for creativity
        
        self.debug = Config.DEBUG
        
        self._log("📋 AssignmentPlannerAgent initialized")
        self._log(f"   Model: {self.model}")
    
    def plan_assignment(self, content_map: Dict[str, Any]) -> Dict[str, Any]:
        """
        Plan a programming assignment based on learning content analysis
        
        Args:
            content_map: Content map from LearningAnalyzerAgent
            
        Returns:
            Assignment plan dictionary containing:
                - assignment_metadata: Title, points, time, difficulty
                - problems: List of problem specifications
                - problem_dependencies: Dependencies between problems
                - topic_coverage: Which problems cover which topics
        """
        self._log("\n" + "=" * 70)
        self._log("📋 PLANNING ASSIGNMENT")
        self._log("=" * 70)
        
        # Validate input
        if not content_map or "topics" not in content_map:
            raise ValueError("Invalid content_map: must have 'topics' key")
        
        self._log(f"   Topics to cover: {len(content_map['topics'])}")
        self._log(f"   Difficulty level: {content_map.get('difficulty_level', 'intermediate')}")
        
        # Build prompt
        content_map_json = json.dumps(content_map, indent=2)
        user_prompt = ASSIGNMENT_PLANNER_USER_PROMPT.format(
            content_map=content_map_json
        )
        
        # Call LLM
        self._log("\n   Generating assignment plan with LLM...")
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": ASSIGNMENT_PLANNER_SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=self.temperature,
                max_tokens=self.max_tokens
            )
            
            response_text = response.choices[0].message.content.strip()
            self._log(f"      LLM response received ({len(response_text)} chars)")
            
            # Parse response
            self._log("   Parsing assignment plan...")
            assignment_plan = self._parse_response(response_text)
            
            # Validate and enhance
            self._log("   Validating assignment plan...")
            assignment_plan = self._validate_assignment_plan(assignment_plan, content_map)
            
            self._log("\n" + "=" * 70)
            self._log("✅ PLANNING COMPLETE")
            self._log(f"   Problems: {len(assignment_plan['problems'])}")
            self._log(f"   Total points: {assignment_plan['assignment_metadata']['total_points']}")
            self._log(f"   Difficulty: {assignment_plan['assignment_metadata']['difficulty_level']}")
            self._log("=" * 70)
            
            return assignment_plan
            
        except Exception as e:
            self._log(f"\n   ❌ Error during planning: {e}")
            raise
    
    def _parse_response(self, response_text: str) -> Dict[str, Any]:
        """
        Parse LLM response into assignment plan
        
        Args:
            response_text: Raw LLM response
            
        Returns:
            Parsed assignment plan dictionary
        """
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
            assignment_plan = json.loads(cleaned)
            return assignment_plan
            
        except json.JSONDecodeError as e:
            self._log(f"      ⚠️  JSON parse error: {e}")
            self._log(f"      Response preview: {cleaned[:200]}...")
            
            # Return default structure
            return self._get_default_plan()
    
    def _validate_assignment_plan(
        self, 
        plan: Dict[str, Any],
        content_map: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Validate and normalize assignment plan
        
        Args:
            plan: Raw plan from LLM
            content_map: Original content map
            
        Returns:
            Validated assignment plan
        """
        # Ensure assignment_metadata exists
        if "assignment_metadata" not in plan:
            plan["assignment_metadata"] = {}
        
        metadata = plan["assignment_metadata"]
        
        # Set defaults for metadata
        if "title" not in metadata:
            topics_str = ", ".join(content_map["topics"][:2])
            metadata["title"] = f"Assignment: {topics_str}"
        
        if "difficulty_level" not in metadata:
            metadata["difficulty_level"] = content_map.get("difficulty_level", "intermediate")
        
        # Ensure problems exist
        if "problems" not in plan or not isinstance(plan["problems"], list):
            plan["problems"] = []
        
        # Validate each problem
        validated_problems = []
        total_points = 0
        
        for idx, problem in enumerate(plan["problems"]):
            validated_problem = self._validate_problem(problem, idx + 1)
            validated_problems.append(validated_problem)
            total_points += validated_problem["points"]
        
        plan["problems"] = validated_problems
        
        # Update total points
        metadata["total_points"] = total_points
        
        # Set estimated time if missing
        if "estimated_time" not in metadata:
            time_per_point = 10  # 10 minutes per point
            total_minutes = total_points * time_per_point
            hours = total_minutes // 60
            minutes = total_minutes % 60
            if hours > 0:
                metadata["estimated_time"] = f"{hours}h {minutes}m" if minutes > 0 else f"{hours}h"
            else:
                metadata["estimated_time"] = f"{minutes}m"
        
        # Ensure dependencies exist
        if "problem_dependencies" not in plan:
            plan["problem_dependencies"] = []
        
        # Ensure topic_coverage exists
        if "topic_coverage" not in plan:
            plan["topic_coverage"] = self._generate_topic_coverage(plan["problems"])
        
        return plan
    
    def _validate_problem(self, problem: Dict[str, Any], number: int) -> Dict[str, Any]:
        """Validate individual problem specification"""
        
        validated = {
            "problem_number": problem.get("problem_number", number),
            "title": problem.get("title", f"Problem {number}"),
            "topic": problem.get("topic", "General"),
            "concepts": problem.get("concepts", []),
            "difficulty": problem.get("difficulty", "medium"),
            "points": problem.get("points", 5),
            "estimated_time": problem.get("estimated_time", "30 minutes"),
            "problem_type": problem.get("problem_type", "function"),
            "requirements": problem.get("requirements", []),
            "hints": problem.get("hints", []),
            "expected_input": problem.get("expected_input", "To be specified"),
            "expected_output": problem.get("expected_output", "To be specified"),
            "test_cases_needed": problem.get("test_cases_needed", 5),
            "common_mistakes": problem.get("common_mistakes", [])
        }
        
        # Validate difficulty
        if validated["difficulty"] not in ["easy", "medium", "hard"]:
            validated["difficulty"] = "medium"
        
        # Validate problem_type
        valid_types = ["function", "class", "script", "algorithm"]
        if validated["problem_type"] not in valid_types:
            validated["problem_type"] = "function"
        
        # Ensure reasonable points
        if validated["points"] < 1:
            validated["points"] = 1
        elif validated["points"] > 15:
            validated["points"] = 15
        
        # Ensure test_cases_needed is reasonable
        if validated["test_cases_needed"] < 3:
            validated["test_cases_needed"] = 3
        elif validated["test_cases_needed"] > 10:
            validated["test_cases_needed"] = 10
        
        return validated
    
    def _generate_topic_coverage(self, problems: List[Dict[str, Any]]) -> Dict[str, List[str]]:
        """Generate topic coverage map from problems"""
        
        coverage = {}
        
        for problem in problems:
            topic = problem.get("topic", "General")
            problem_title = problem.get("title", f"Problem {problem.get('problem_number')}")
            
            if topic not in coverage:
                coverage[topic] = []
            
            coverage[topic].append(problem_title)
        
        return coverage
    
    def _get_default_plan(self) -> Dict[str, Any]:
        """Get default assignment plan structure"""
        return {
            "assignment_metadata": {
                "title": "Programming Assignment",
                "total_points": 10,
                "estimated_time": "2 hours",
                "difficulty_level": "intermediate"
            },
            "problems": [
                {
                    "problem_number": 1,
                    "title": "Basic Problem",
                    "topic": "Programming Fundamentals",
                    "concepts": [],
                    "difficulty": "easy",
                    "points": 5,
                    "estimated_time": "30 minutes",
                    "problem_type": "function",
                    "requirements": ["Implement the required functionality"],
                    "hints": [],
                    "expected_input": "Various test inputs",
                    "expected_output": "Correct results",
                    "test_cases_needed": 5,
                    "common_mistakes": []
                },
                {
                    "problem_number": 2,
                    "title": "Intermediate Problem",
                    "topic": "Programming Fundamentals",
                    "concepts": [],
                    "difficulty": "medium",
                    "points": 5,
                    "estimated_time": "30 minutes",
                    "problem_type": "function",
                    "requirements": ["Implement the required functionality"],
                    "hints": [],
                    "expected_input": "Various test inputs",
                    "expected_output": "Correct results",
                    "test_cases_needed": 5,
                    "common_mistakes": []
                }
            ],
            "problem_dependencies": [],
            "topic_coverage": {
                "Programming Fundamentals": ["Basic Problem", "Intermediate Problem"]
            }
        }
    
    def print_assignment_plan(self, plan: Dict[str, Any]):
        """
        Pretty print the assignment plan
        
        Args:
            plan: Assignment plan dictionary
        """
        metadata = plan["assignment_metadata"]
        
        print("\n" + "=" * 70)
        print("ASSIGNMENT PLAN")
        print("=" * 70)
        
        print(f"\n📚 {metadata['title']}")
        print(f"   Difficulty: {metadata['difficulty_level'].upper()}")
        print(f"   Total Points: {metadata['total_points']}")
        print(f"   Estimated Time: {metadata['estimated_time']}")
        
        print(f"\n📝 PROBLEMS ({len(plan['problems'])}):")
        print("-" * 70)
        
        for problem in plan["problems"]:
            num = problem["problem_number"]
            title = problem["title"]
            difficulty = problem["difficulty"]
            points = problem["points"]
            topic = problem["topic"]
            
            print(f"\n  Problem {num}: {title}")
            print(f"  ├─ Topic: {topic}")
            print(f"  ├─ Difficulty: {difficulty.upper()} ({points} points)")
            print(f"  ├─ Time: {problem['estimated_time']}")
            print(f"  ├─ Type: {problem['problem_type']}")
            
            if problem.get("concepts"):
                print(f"  ├─ Concepts: {', '.join(problem['concepts'])}")
            
            if problem.get("requirements"):
                print(f"  ├─ Requirements:")
                for req in problem["requirements"][:2]:  # Show first 2
                    print(f"  │  • {req}")
            
            if problem.get("hints"):
                print(f"  └─ Hints: {len(problem['hints'])} provided")
        
        if plan.get("problem_dependencies"):
            print(f"\n🔗 DEPENDENCIES:")
            for dep in plan["problem_dependencies"]:
                prob = dep["problem"]
                requires = dep["requires"]
                reason = dep.get("reason", "")
                print(f"   Problem {prob} requires: {requires}")
                if reason:
                    print(f"   └─ {reason}")
        
        if plan.get("topic_coverage"):
            print(f"\n📊 TOPIC COVERAGE:")
            for topic, problems in plan["topic_coverage"].items():
                print(f"   {topic}: {len(problems)} problem(s)")
        
        print("\n" + "=" * 70)
    
    def save_assignment_plan(self, plan: Dict[str, Any], output_path: str):
        """
        Save assignment plan to JSON file
        
        Args:
            plan: Assignment plan to save
            output_path: Output file path
        """
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(plan, f, indent=2, ensure_ascii=False)
        
        self._log(f"   💾 Assignment plan saved: {output_path}")
    
    def load_assignment_plan(self, input_path: str) -> Dict[str, Any]:
        """
        Load assignment plan from JSON file
        
        Args:
            input_path: Input file path
            
        Returns:
            Loaded assignment plan
        """
        with open(input_path, 'r', encoding='utf-8') as f:
            plan = json.load(f)
        
        self._log(f"   📂 Assignment plan loaded: {input_path}")
        return plan
    
    def _log(self, msg: str):
        """Log message if debug enabled"""
        if self.debug:
            print(msg)

if __name__ == "__main__":
    import sys
    
    if len(sys.argv) < 2:
        print("Usage: python assignment_planner_agent.py <content_map.json>")
        print("\nOr chain with analyzer:")
        print("  python learning_analyzer_agent.py notebook.ipynb")
        print("  python assignment_planner_agent.py notebook_content_map.json")
        sys.exit(1)
    
    content_map_path = sys.argv[1]
    
    try:
        # Load content map
        with open(content_map_path, 'r') as f:
            content_map = json.load(f)
        
        print(f"✅ Loaded content map from: {content_map_path}")
        
        # Initialize planner
        planner = AssignmentPlannerAgent()
        
        # Plan assignment
        assignment_plan = planner.plan_assignment(content_map)
        
        # Print results
        planner.print_assignment_plan(assignment_plan)
        
        # Save results
        output_path = content_map_path.replace("_content_map.json", "_assignment_plan.json")
        planner.save_assignment_plan(assignment_plan, output_path)
        
        print(f"\n✅ Planning complete!")
        print(f"   Assignment plan saved to: {output_path}")
        
    except FileNotFoundError:
        print(f"❌ Error: File '{content_map_path}' not found.")
        sys.exit(1)
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)