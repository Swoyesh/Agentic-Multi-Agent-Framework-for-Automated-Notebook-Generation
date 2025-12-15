"""
Planner Agent - PURE LLM-based planning with NO rule-based fallback
Raises errors if LLM fails instead of falling back
"""
import json
from typing import Dict, List, Optional, Any
from dataclasses import dataclass
from pathlib import Path
from groq import Groq
from config import Config
from agents.analyzer_agent import AnalyzerAgent


@dataclass
class Tool:
    """Tool definition with metadata."""
    name: str
    description: str
    category: str
    prerequisites: List[str]


class ToolCatalog:
    """Catalog of all available tools with dependencies."""
    
    TOOLS = [
        Tool(
            name="analyze_learning_notebook",
            description="Extract topics from pure teaching material. ONLY if problems.count == 0",
            category="analysis",
            prerequisites=[]
        ),
        Tool(
            name="assignment_plan_generation",
            description="Plan assignment structure. ONLY if no problems exist",
            category="planning",
            prerequisites=["analyze_learning_notebook"]
        ),
        Tool(
            name="generate_problems",
            description="Generate problem statements. ONLY if problems.count == 0",
            category="generation",
            prerequisites=["assignment_plan_generation"]
        ),
        Tool(
            name="solution_generator",
            description="Generate solutions. ONLY if solutions need generation (NOT for complete_unmarked)",
            category="generation",
            prerequisites=["problems exist"]
        ),
        Tool(
            name="solution_validator",
            description="Execute solutions to verify. Optional after solution_generator",
            category="validation",
            prerequisites=["solution_generator"]
        ),
        Tool(
            name="enhanced_test_planner",
            description="Plan test strategies. Optional before test_generator",
            category="planning",
            prerequisites=["solutions exist"]
        ),
        Tool(
            name="assignment_assembler",
            description="CRITICAL: Combine problems+solutions. ONLY if solution_generator ran. MUST run BEFORE test_generator/format_notebook/metadata_planner_injector",
            category="assembly",
            prerequisites=["solution_generator"]
        ),
        Tool(
            name="test_generator",
            description="Generate test cells. ONLY if tests.recommendation == 'generate'",
            category="generation",
            prerequisites=["notebook structure exists"]
        ),
        Tool(
            name="format_notebook",
            description="Clean formatting, add markers. ONLY if formatting.recommendation == 'format'",
            category="formatting",
            prerequisites=["notebook structure exists"]
        ),
        Tool(
            name="metadata_planner_injector",
            description="Inject nbgrader metadata. ONLY if metadata.recommendation == 'inject'",
            category="metadata",
            prerequisites=["notebook structure exists"]
        ),
        Tool( 
            name="notebook_validator",
            description="Final validation. Optional but recommended",
            category="validation",
            prerequisites=["notebook structure"]
        ),
        Tool(
            name="create_notebook",
            description="Write .ipynb to disk. ALWAYS LAST",
            category="output",
            prerequisites=["notebook_data"]
        ),
        Tool(
            name="testing_generation",
            description="Test the solutions and tests generated in a separate environment",
            category="testing",
            prerequisites=["notebook_data", "analysis"]
        )
    ]
    
    @classmethod
    def get_tool_names(cls) -> List[str]:
        return [tool.name for tool in cls.TOOLS]
    
    @classmethod
    def format_for_prompt(cls) -> str:
        by_category = {}
        for tool in cls.TOOLS:
            if tool.category not in by_category:
                by_category[tool.category] = []
            by_category[tool.category].append(tool)
        
        lines = []
        category_order = ["analysis", "planning", "generation", "validation", 
                         "assembly", "formatting", "metadata", "output"]
        
        for category in category_order:
            if category in by_category:
                lines.append(f"\n{category.upper()}:")
                for tool in by_category[category]:
                    lines.append(f"  • {tool.name}")
                    lines.append(f"    {tool.description}")
        
        return "\n".join(lines)


class PlannerAgent:
    """Pure LLM-based planner - raises errors on failure instead of fallback."""
    
    def __init__(self):
        Config.validate()
        self.analyzer = AnalyzerAgent()
        self.client = Groq(api_key=Config.GROQ_API_KEY)
        self.model = Config.GROQ_MODEL_NAME
    
    def process_notebook(
        self,
        input_path: str,
        output_path: Optional[str] = None
    ) -> Dict[str, Any]:
        """Main entry point: analyze notebook and generate execution plan."""
        
        if output_path is None:
            p = Path(input_path)
            output_path = str(p.parent / f"{p.stem}_nbgrader.ipynb")
        
        context = {
            "input_path": input_path,
            "output_path": output_path,
            "notebook_data": None,
            "analysis": None,
            "inspection": None,
        }
        
        try:
            print("→ Parsing notebook structure...")
            from utils.tool_functions import parse_notebook
            context["notebook_data"] = parse_notebook(input_path)
            
            print("→ Running deep analysis with AnalyzerAgent...")
            analysis_result = self.analyzer.analyze_notebook(context["notebook_data"])
            context["analysis"] = analysis_result["cells"]
            context["inspection"] = analysis_result["quality_analysis"]
            
            self._display_analysis_summary(context["inspection"])
            
            print("\n→ Generating intelligent execution plan with LLM...")
            plan = self._generate_llm_plan(context["inspection"])
            
            # Validate plan
            self._validate_plan(plan, context["inspection"])
            
            return {
                "success": True,
                "plan": plan,
                "context": context,
                "final_quality": context["inspection"]
            }
            
        except Exception as e:
            if Config.DEBUG:
                import traceback
                traceback.print_exc()
            
            return {
                "success": False,
                "error": str(e),
                "context": context
            }
    
    def _display_analysis_summary(self, inspection: Dict) -> None:
        """Display analysis summary."""
        print("\n📊 Quality Analysis Summary:")
        
        problems = inspection.get("problems", {})
        solutions = inspection.get("solutions", {})
        tests = inspection.get("tests", {})
        metadata = inspection.get("metadata", {})
        overall = inspection.get("overall", {})
        
        print(f"  Problems:  {problems.get('count', 0)} found - {problems.get('quality', 'unknown')}")
        print(f"  Solutions: {solutions.get('coverage', 0)}% coverage - {solutions.get('quality', 'unknown')}")
        print(f"  Tests:     {tests.get('coverage', 0)}% coverage - {tests.get('quality', 'unknown')}")
        print(f"  Metadata:  {metadata.get('proper_coverage', 0)}% proper - {metadata.get('quality', 'unknown')}")
        print(f"  Status:    {overall.get('status', 'UNKNOWN')}")
        print(f"  Readiness: {overall.get('readiness', 'unknown')}")
    
    def _generate_llm_plan(self, inspection: Dict) -> List[str]:
        """
        Generate plan using LLM ONLY - no fallback.
        Raises exception if LLM fails.
        """
        
        prompt = self._build_planning_prompt(inspection)
        
        try:
            # Call LLM with retry logic
            max_retries = 3
            last_error = None
            
            for attempt in range(max_retries):
                try:
                    response = self.client.chat.completions.create(
                        model=self.model,
                        temperature=0.1,
                        max_tokens=2000,
                        response_format={"type": "json_object"},
                        messages=[
                            {
                                "role": "system",
                                "content": (
                                    "You are an expert nbgrader workflow planner. "
                                    "Analyze the notebook state and generate a MINIMAL, DYNAMIC plan. "
                                    "ONLY include tools that are NECESSARY based on recommendations. "
                                    "CRITICAL: If solutions.quality is 'complete' or 'complete_unmarked', "
                                    "DO NOT include solution_generator or assignment_assembler. "
                                    "Return ONLY valid JSON: {\"plan\": [\"tool1\", \"tool2\"], \"reasoning\": \"explanation\"}."
                                )
                            },
                            {
                                "role": "user",
                                "content": prompt
                            }
                        ]
                    )
                    
                    raw_content = response.choices[0].message.content.strip()
                    
                    # Try to parse JSON
                    data = self._parse_llm_json(raw_content)
                    
                    plan = data.get("plan", [])
                    reasoning = data.get("reasoning", "")
                    
                    if not plan:
                        raise ValueError("LLM returned empty plan")
                    
                    # Validate tool names
                    valid_tools = ToolCatalog.get_tool_names()
                    invalid_tools = [t for t in plan if t not in valid_tools]
                    
                    if invalid_tools:
                        raise ValueError(f"LLM returned invalid tools: {invalid_tools}")
                    
                    print(f"✅ LLM plan generated successfully (attempt {attempt + 1})")
                    if Config.DEBUG:
                        print(f"Reasoning: {reasoning}")
                        print(f"Plan: {plan}")
                    
                    return plan
                    
                except json.JSONDecodeError as e:
                    last_error = f"JSON parsing failed: {e}"
                    if Config.DEBUG:
                        print(f"❌ Attempt {attempt + 1} failed: {last_error}")
                        print(f"Response snippet: {raw_content[:500]}")
                    
                    if attempt < max_retries - 1:
                        print(f"⚠ Retrying ({attempt + 2}/{max_retries})...")
                        continue
                    else:
                        raise
                
                except Exception as e:
                    last_error = str(e)
                    if "rate_limit" in str(e).lower():
                        raise Exception(
                            f"❌ GROQ RATE LIMIT HIT: {e}\n"
                            "Please wait or upgrade your Groq tier.\n"
                            "Cannot generate plan without LLM."
                        )
                    
                    if attempt < max_retries - 1:
                        print(f"⚠ Attempt {attempt + 1} failed: {e}")
                        print(f"⚠ Retrying ({attempt + 2}/{max_retries})...")
                        continue
                    else:
                        raise
            
            # If we get here, all retries failed
            raise Exception(f"❌ LLM planning failed after {max_retries} attempts. Last error: {last_error}")
            
        except Exception as e:
            # Re-raise with clear message - NO FALLBACK
            raise Exception(
                f"❌ LLM PLANNING FAILED: {e}\n"
                "This planner requires LLM to generate plans.\n"
                "Please check:\n"
                "  1. Groq API key is valid\n"
                "  2. Rate limits not exceeded\n"
                "  3. Model is available\n"
                "Cannot proceed without LLM-generated plan."
            )
    
    def _parse_llm_json(self, raw_content: str) -> Dict[str, Any]:
        """Parse LLM JSON response with aggressive cleaning."""
        
        cleaned = raw_content.strip()
        
        # Remove markdown code fences
        if cleaned.startswith("```json"):
            cleaned = cleaned[7:]
        elif cleaned.startswith("```"):
            cleaned = cleaned[3:]
        
        if cleaned.endswith("```"):
            cleaned = cleaned[:-3]
        
        cleaned = cleaned.strip()
        
        # Try to parse
        try:
            return json.loads(cleaned)
        except json.JSONDecodeError as e:
            # Try to find JSON object boundaries
            start = cleaned.find('{')
            end = cleaned.rfind('}')
            
            if start != -1 and end != -1:
                json_str = cleaned[start:end+1]
                try:
                    return json.loads(json_str)
                except:
                    pass
            
            # Give up
            raise ValueError(
                f"Cannot parse LLM response as JSON: {e}\n"
                f"Response: {cleaned[:500]}"
            )
    
    def _build_planning_prompt(self, inspection: Dict) -> str:
        """Build improved planning prompt."""
        
        tools_desc = ToolCatalog.format_for_prompt()
        
        problems = inspection.get("problems", {})
        solutions = inspection.get("solutions", {})
        tests = inspection.get("tests", {})
        metadata = inspection.get("metadata", {})
        formatting = inspection.get("formatting", {})
        overall = inspection.get("overall", {})
        
        prompt = f"""
NOTEBOOK STATE ANALYSIS:
========================

PROBLEMS: {problems.get('count', 0)} found
  Quality: {problems.get('quality', 'unknown')}
  Recommendation: {problems.get('recommendation', 'skip')}

SOLUTIONS: {solutions.get('coverage', 0)}% coverage
  Real solutions: {solutions.get('real_solutions', 0)}
  Placeholders: {solutions.get('placeholders', 0)}
  Quality: {solutions.get('quality', 'unknown')}
  Recommendation: {solutions.get('recommendation', 'skip')}

TESTS: {tests.get('coverage', 0)}% coverage
  Count: {tests.get('count', 0)}
  Quality: {tests.get('quality', 'unknown')}
  Recommendation: {tests.get('recommendation', 'skip')}

METADATA: {metadata.get('proper_coverage', 0)}% proper
  Quality: {metadata.get('quality', 'unknown')}
  Recommendation: {metadata.get('recommendation', 'inject')}

FORMATTING:
  Quality: {formatting.get('quality', 'unknown')}
  Recommendation: {formatting.get('recommendation', 'skip')}

OVERALL STATUS: {overall.get('status', 'UNKNOWN')}

========================
AVAILABLE TOOLS:
{tools_desc}

========================
PLANNING LOGIC:
========================

Follow this EXACT decision tree:

1. CHECK PROBLEMS:
   if problems.count == 0:
       include: analyze_learning_notebook → assignment_plan_generation → generate_problems
   else:
       skip content generation

2. CHECK SOLUTIONS:
   if solutions.quality in ["complete", "complete_unmarked"]:
       skip solution_generator (solutions exist, formatter adds markers)
   elif solutions.recommendation == "generate":
       include: solution_generator + solution_validator

3. CHECK ASSEMBLY:
   if solution_generator in plan:
       include: assignment_assembler
   else:
       skip assembly (solutions already in place)

4. CHECK TESTS:
   if tests.recommendation == "generate":
       include: test_generator
       optionally include: enhanced_test_planner (before test_generator)

5. TEST TESTS (MANDATORY):
    Whenever test_generator is included in the plan:
        MUST include testing_generation immediately after test_generator
    This is required to validate that generated tests are runnable and correct.

6. CHECK FORMATTING:
   if formatting.recommendation == "format":
       include: format_notebook

7. CHECK METADATA:
   if metadata.recommendation == "inject":
       include: metadata_planner_injector

8. VALIDATION (optional):
   consider: notebook_validator

9. ALWAYS END WITH:
   include: create_notebook

========================
CRITICAL RULES:
========================

- assignment_assembler ONLY if solution_generator ran
- testing_generation ONLY if test_generator ran
- testing_generation MUST be included whenever test_generator is used
- assignment_assembler MUST come BEFORE test_generator/format_notebook/metadata_planner_injector
- NEVER generate problems if problems.count > 0
- If solutions.quality is "complete" or "complete_unmarked", DO NOT include solution_generator
- Respect "skip" recommendations - if skip, don't include that tool
- Be MINIMAL - only necessary tools

========================
EXAMPLES:
========================

Example 1 - Complete but unmarked:
{{
  "plan": ["format_notebook", "metadata_planner_injector", "create_notebook"],
  "reasoning": "Solutions are complete but lack markers. Formatter adds markers. No generation needed."
}}

Example 2 - Has placeholders:
{{
  "plan": ["solution_generator", "solution_validator", "assignment_assembler", 
           "test_generator", "testing_generation", "format_notebook", "metadata_planner_injector", "create_notebook"],
  "reasoning": "Solutions are placeholders. Need generation, assembly, tests, formatting, metadata."
}}

Example 3 - No problems:
{{
  "plan": ["analyze_learning_notebook", "assignment_plan_generation", "generate_problems",
           "solution_generator", "solution_validator", "assignment_assembler",
           "test_generator", "testing_generation", "metadata_planner_injector", "create_notebook"],
  "reasoning": "No problems exist. Need full generation pipeline."
}}

Example 4 - Needs new tests:
{{
  "plan": ["test_generator", "testing_generation", "format_notebook", "metadata_planner_injector", "create_notebook"],
  "reasoning": "Tests need generation. After test_generator, run testing_generation to verify the generated tests actually work."
}}

========================

Analyze the state and generate the MINIMAL plan.

Return JSON only:
{{
  "plan": ["tool1", "tool2", ...],
  "reasoning": "Why each tool is needed"
}}
"""
        
        return prompt.strip()
    
    def _validate_plan(self, plan: List[str], inspection: Dict) -> None:
        """Validate plan for consistency."""
        
        if not plan:
            raise ValueError("Generated plan is empty")
        
        # Ensure create_notebook is last
        if plan[-1] != "create_notebook":
            print("⚠ Adding create_notebook to end")
            plan.append("create_notebook")
        
        # Check assembly dependencies
        if "assignment_assembler" in plan:
            assembler_idx = plan.index("assignment_assembler")
            
            # Must have solution_generator before it
            if "solution_generator" not in plan[:assembler_idx]:
                raise ValueError(
                    "PLAN ERROR: assignment_assembler in plan but solution_generator not before it. "
                    "Assembly only needed if generating new solutions."
                )
            
            # Dependent tools must come after
            dependent_tools = ["test_generator", "format_notebook", "metadata_planner_injector"]
            for tool in dependent_tools:
                if tool in plan:
                    tool_idx = plan.index(tool)
                    if tool_idx < assembler_idx:
                        raise ValueError(
                            f"PLAN ERROR: {tool} at position {tool_idx} before "
                            f"assignment_assembler at {assembler_idx}"
                        )
        
        # Check for invalid generation when solutions complete
        solutions = inspection.get("solutions", {})
        if solutions.get("quality") in ["complete", "complete_unmarked"]:
            if "solution_generator" in plan:
                raise ValueError(
                    f"PLAN ERROR: solution_generator in plan but solutions are "
                    f"'{solutions.get('quality')}'. Cannot regenerate complete solutions."
                )
            if "assignment_assembler" in plan:
                raise ValueError(
                    f"PLAN ERROR: assignment_assembler in plan but solutions are complete. "
                    "No assembly needed for existing solutions."
                )
        
        # Check for problem generation when problems exist
        if "generate_problems" in plan or "assignment_plan_generation" in plan:
            if inspection.get("problems", {}).get("count", 0) > 0:
                raise ValueError(
                    "PLAN ERROR: Cannot generate problems when problems already exist"
                )
        
        if Config.DEBUG:
            print(f"✓ Plan validated: {len(plan)} steps")