"""
Planner Agent - LLM-Driven Master Orchestrator
Uses Claude to dynamically decide which agents to call based on notebook analysis
NO FIXED PATHS - purely adaptive with LLM decision-making
"""

from typing import Dict, Any, List, Optional
from dataclasses import dataclass, asdict
from pathlib import Path
import time
import json
from groq import Groq

from config import Config
from core.notebook_parser import NotebookParser
from agents.learning_analyzer_agent import LearningAnalyzerAgent
from agents.analyzer_agent import AnalyzerAgent
from agents.assignment_planner_agent import AssignmentPlannerAgent
from agents.problem_generator_agent import ProblemGeneratorAgent
from agents.solution_generator_agent import SolutionGeneratorAgent
from agents.solution_validator_agent import SolutionValidatorAgent
from agents.assignment_assembler_agent import AssignmentAssemblerAgent
from agents.test_generator_agent import TestGeneratorAgent
from agents.formatter_agent import FormatterAgent
from agents.metadata_planner import MetadataPlanner
from agents.validator_agent import ValidatorAgent
from core.metadata_injector import MetadataInjector
from core.notebook_writer import NotebookWriter


@dataclass
class NotebookState:
    """Detailed notebook state analysis"""
    total_cells: int
    markdown_cells: int
    code_cells: int
    problem_count: int
    solution_count: int
    test_count: int
    has_teaching_content: bool
    has_examples: bool
    has_explanations: bool
    solutions_complete: bool
    solutions_have_markers: bool
    tests_comprehensive: bool
    tests_have_markers: bool
    has_metadata: bool
    metadata_cells_count: int
    metadata_complete: bool
    needs_formatting: bool
    has_placeholders: bool
    is_teaching_notebook: bool
    is_incomplete_assignment: bool
    is_ready_for_metadata: bool


class PlannerAgent:
    """
    LLM-Driven Master Orchestrator
    
    Key Principles:
    - LLM analyzes notebook state and decides actions
    - LLM generates tool calls dynamically
    - Planner routes tool calls to actual agent methods
    - Continues until LLM determines completion
    """
    
    # Define available tools that LLM can call
    AVAILABLE_TOOLS = [
        {
            "name": "analyze_learning_content",
            "description": "Analyze teaching content in notebook to extract topics, concepts, and learning objectives. Use this when notebook contains educational material but no problems yet.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "reason": {"type": "string", "description": "Why this analysis is needed"}
                },
                "required": ["reason"]
            }
        },
        {
            "name": "plan_assignment_structure",
            "description": "Design assignment structure with problems based on learning content. Use after analyzing learning content.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "reason": {"type": "string", "description": "Why planning is needed"}
                },
                "required": ["reason"]
            }
        },
        {
            "name": "generate_problems",
            "description": "Generate problem statements as markdown cells. Use after planning assignment structure.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "reason": {"type": "string", "description": "Why generating problems"}
                },
                "required": ["reason"]
            }
        },
        {
            "name": "generate_solutions",
            "description": "Generate reference solutions for problems. Use when problems exist but solutions are missing or incomplete.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "problems_only": {"type": "boolean", "description": "Only generate for existing problems"},
                    "reason": {"type": "string", "description": "Why generating solutions"}
                },
                "required": ["reason"]
            }
        },
        {
            "name": "validate_solutions",
            "description": "Execute and verify solution correctness. Use after generating solutions to ensure they work.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "reason": {"type": "string", "description": "Why validating"}
                },
                "required": ["reason"]
            }
        },
        {
            "name": "assemble_notebook",
            "description": "Combine problems and solutions into complete notebook structure. Use after generating and validating solutions.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "reason": {"type": "string", "description": "Why assembling"}
                },
                "required": ["reason"]
            }
        },
        {
            "name": "analyze_notebook_structure",
            "description": "Analyze notebook cells to understand their purposes and structure. Use when you need to understand what's in the notebook or after making changes.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "reason": {"type": "string", "description": "Why analyzing structure"}
                },
                "required": ["reason"]
            }
        },
        {
            "name": "generate_tests",
            "description": "Generate test cases for solutions. Use when tests are missing or need regeneration.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "with_strategy": {"type": "boolean", "description": "Use test strategy from assignment plan"},
                    "reason": {"type": "string", "description": "Why generating tests"}
                },
                "required": ["reason"]
            }
        },
        {
            "name": "format_notebook",
            "description": "Format cells with proper markers (BEGIN SOLUTION, BEGIN HIDDEN TESTS) and placeholders. Use when formatting is needed.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "reason": {"type": "string", "description": "Why formatting"}
                },
                "required": ["reason"]
            }
        },
        {
            "name": "plan_metadata",
            "description": "Plan nbgrader metadata structure for cells. Use before injecting metadata.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "reason": {"type": "string", "description": "Why planning metadata"}
                },
                "required": ["reason"]
            }
        },
        {
            "name": "inject_metadata",
            "description": "Add nbgrader metadata to cells. Use after planning metadata.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "reason": {"type": "string", "description": "Why injecting metadata"}
                },
                "required": ["reason"]
            }
        },
        {
            "name": "validate_notebook",
            "description": "Check notebook for nbgrader compliance. Use as final validation step.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "reason": {"type": "string", "description": "Why validating"}
                },
                "required": ["reason"]
            }
        },
        {
            "name": "write_notebook",
            "description": "Save processed notebook to output file. Use as the final step when all processing is complete.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "reason": {"type": "string", "description": "Why writing"}
                },
                "required": ["reason"]
            }
        },
        {
            "name": "complete_processing",
            "description": "Mark processing as complete. Use when notebook is fully processed and no more actions needed.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "summary": {"type": "string", "description": "Summary of what was accomplished"}
                },
                "required": ["summary"]
            }
        }
    ]
    
    def __init__(self, validate: bool = True, max_iterations: int = 20):
        """Initialize the agentic planner"""
        Config.validate()
        
        self.debug = Config.DEBUG
        self.validate = validate
        self.max_iterations = max_iterations
        
        # Initialize Claude client
        self.client = Groq(api_key=Config.GROQ_API_KEY)
        
        # Initialize all agents
        self.parser = NotebookParser()
        self.learning_analyzer = LearningAnalyzerAgent()
        self.analyzer = AnalyzerAgent()
        self.assignment_planner = AssignmentPlannerAgent()
        self.problem_generator = ProblemGeneratorAgent()
        self.solution_generator = SolutionGeneratorAgent()
        self.solution_validator = SolutionValidatorAgent()
        self.assembler = AssignmentAssemblerAgent()
        self.test_generator = TestGeneratorAgent()
        self.formatter = FormatterAgent()
        self.metadata_planner = MetadataPlanner()
        self.metadata_injector = MetadataInjector()
        self.validator = ValidatorAgent()
        self.writer = NotebookWriter()
        
        self._log("🎯 AgenticPlannerAgent initialized (LLM-Driven Orchestrator)")
        self._log(f"   Available tools: {len(self.AVAILABLE_TOOLS)}")
        self._log(f"   Max iterations: {max_iterations}")
    
    def process_notebook(
        self,
        input_path: str,
        output_path: Optional[str] = None,
        force_regenerate_tests: bool = False,
        skip_validation: bool = False
    ) -> Dict[str, Any]:
        """
        Process notebook with LLM-driven orchestration
        """
        start_time = time.time()
        
        print("\n" + "=" * 70)
        print("🤖 LLM-DRIVEN NOTEBOOK PROCESSING")
        print("=" * 70)
        print(f"Input: {input_path}")
        print("=" * 70)
        
        # Generate output path
        if output_path is None:
            input_path_obj = Path(input_path)
            output_path = str(input_path_obj.parent / f"{input_path_obj.stem}_nbgrader.ipynb")
        
        try:
            # Parse notebook
            print("\n📊 PHASE 1: ANALYZING NOTEBOOK")
            print("-" * 70)
            notebook_data = self.parser.parse(input_path)
            state = self._analyze_state(notebook_data)
            self._print_state(state)
            
            # LLM-driven execution
            print("\n🤖 PHASE 2: LLM-DRIVEN ORCHESTRATION")
            print("-" * 70)
            
            result = self._llm_driven_execution(
                notebook_data,
                state,
                output_path,
                force_regenerate_tests,
                skip_validation
            )
            
            # Summary
            elapsed_time = time.time() - start_time
            print("\n" + "=" * 70)
            print("✅ PROCESSING COMPLETE")
            print("=" * 70)
            print(f"Steps executed: {result.get('steps_executed', 0)}")
            print(f"Time: {elapsed_time:.1f}s")
            print(f"Output: {output_path}")
            print("=" * 70)
            
            result["elapsed_time"] = elapsed_time
            result["input_path"] = input_path
            result["output_path"] = output_path
            
            return result
            
        except Exception as e:
            elapsed_time = time.time() - start_time
            print("\n" + "=" * 70)
            print("❌ PROCESSING FAILED")
            print("=" * 70)
            print(f"Error: {e}")
            print(f"Time: {elapsed_time:.1f}s")
            print("=" * 70)
            
            import traceback
            traceback.print_exc()
            
            return {
                "success": False,
                "error": str(e),
                "elapsed_time": elapsed_time
            }
    
    def _llm_driven_execution(
        self,
        notebook_data: Dict[str, Any],
        state: NotebookState,
        output_path: str,
        force_regenerate_tests: bool,
        skip_validation: bool
    ) -> Dict[str, Any]:
        """Execute with LLM making all decisions"""
        
        # Execution context
        context = {
            "notebook": notebook_data,
            "state": state,
            "output_path": output_path,
            "content_map": None,
            "assignment_plan": None,
            "problems": None,
            "solutions": None,
            "analysis": None,
            "metadata_plan": None,
            "validation": None
        }
        
        # Initial system message with context
        initial_message = self._create_initial_prompt(
            state,
            force_regenerate_tests,
            skip_validation
        )

        system_prompt = "You are a planner agent that creates a dynamic flow of what should be the workflow of the agent and which agent should be called after which one."

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": initial_message},
        ]
        
        steps_executed = 0
        completed = False
        
        # Agentic loop
        for iteration in range(self.max_iterations):
            print(f"\n🔄 Iteration {iteration + 1}/{self.max_iterations}")
            
            try:
                # Get LLM decision
                response = self.client.chat.completions.create(
                    model=Config.GROQ_MODEL_NAME,
                    max_tokens=2500,
                    tools=self.AVAILABLE_TOOLS,
                    temperature=0.1,
                    messages=messages
                )
                
                # Process LLM response
                assistant_message = {"role": "assistant", "content": response.content}\
                
                # Check for tool calls
                tool_uses = [block for block in response.content if block.type == "tool_use"]
                
                if not tool_uses:
                    # LLM provided text response without tool call
                    text_content = [block.text for block in response.content if hasattr(block, "text")]
                    if text_content:
                        print(f"💭 LLM: {text_content[0]}")
                    break
                
                # Execute each tool call
                tool_results = []
                for tool_use in tool_uses:
                    tool_name = tool_use.name
                    tool_input = tool_use.input
                    
                    print(f"\n🔧 Tool: {tool_name}")
                    print(f"   Reason: {tool_input.get('reason', 'N/A')}")
                    
                    # Check for completion
                    if tool_name == "complete_processing":
                        completed = True
                        result_content = f"✅ Processing complete: {tool_input.get('summary', '')}"
                        tool_results.append({
                            "type": "tool_result",
                            "tool_use_id": tool_use.id,
                            "content": result_content
                        })
                        break
                    
                    # Execute tool
                    result = self._execute_tool(tool_name, tool_input, context)
                    steps_executed += 1
                    
                    # Add result to conversation
                    result_content = json.dumps(result, indent=2) if isinstance(result, dict) else str(result)
                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": tool_use.id,
                        "content": f"✅ Success: {result_content}"
                    })
                
                # Add tool results to conversation
                messages.append({"role": "user", "content": tool_results})
                
                if completed:
                    break
                    
            except Exception as e:
                print(f"❌ Error in iteration {iteration + 1}: {e}")
                raise
        
        if not completed and iteration >= self.max_iterations - 1:
            print(f"\n⚠️  Warning: Reached max iterations ({self.max_iterations})")
        
        return {
            "success": True,
            "steps_executed": steps_executed,
            "iterations": iteration + 1,
            "validation": context.get("validation")
        }
    
    def _execute_tool(
        self,
        tool_name: str,
        tool_input: Dict[str, Any],
        context: Dict[str, Any]
    ) -> Any:
        """Route tool call to appropriate agent method"""
        
        notebook = context["notebook"]
        
        # Map tool names to agent methods
        if tool_name == "analyze_learning_content":
            result = self.learning_analyzer.analyze(notebook)
            context["content_map"] = result
            return {"status": "analyzed", "topics_found": len(result.get("topics", []))}
        
        elif tool_name == "plan_assignment_structure":
            result = self.assignment_planner.plan_assignment(context["content_map"])
            context["assignment_plan"] = result
            return {"status": "planned", "problems_count": len(result.get("problems", []))}
        
        elif tool_name == "generate_problems":
            result = self.problem_generator.generate_problems(context["assignment_plan"])
            context["problems"] = result
            return {"status": "generated", "problems_count": len(result)}
        
        elif tool_name == "generate_solutions":
            problems_only = tool_input.get("problems_only", False)
            result = self.solution_generator.generate_solutions(
                context["problems"],
                problems_only=problems_only
            )
            context["solutions"] = result
            return {"status": "generated", "solutions_count": len(result)}
        
        elif tool_name == "validate_solutions":
            result = self.solution_validator.validate_solutions(context["solutions"])
            context["solutions"] = result
            valid_count = sum(1 for s in result if s.get("valid", False))
            return {"status": "validated", "valid_count": valid_count, "total": len(result)}
        
        elif tool_name == "assemble_notebook":
            result = self.assembler.assemble(context["problems"], context["solutions"])
            context["notebook"] = result
            notebook = result
            return {"status": "assembled", "cells_count": len(result.get("cells", []))}
        
        elif tool_name == "analyze_notebook_structure":
            result = self.analyzer.analyze_notebook(notebook)
            context["analysis"] = result
            return {"status": "analyzed", "cells_analyzed": len(result.get("cells", []))}
        
        elif tool_name == "generate_tests":
            with_strategy = tool_input.get("with_strategy", False)
            test_strategy = None
            
            if with_strategy and context.get("assignment_plan"):
                test_strategy = self._extract_test_strategy(context["assignment_plan"])
            
            result, tests_info = self.test_generator.generate_tests(
                notebook,
                context.get("analysis"),
                test_strategy=test_strategy
            )
            context["notebook"] = result
            notebook = result
            return {"status": "generated", "tests_added": len(tests_info)}
        
        elif tool_name == "format_notebook":
            if not context.get("analysis"):
                context["analysis"] = self.analyzer.analyze_notebook(notebook)
            
            preliminary_metadata = self.metadata_planner.plan_metadata(
                notebook,
                context["analysis"]
            )
            
            result, format_info = self.formatter.format_notebook(
                notebook,
                preliminary_metadata
            )
            context["notebook"] = result
            notebook = result
            return {"status": "formatted", "cells_formatted": len(format_info)}
        
        elif tool_name == "plan_metadata":
            result = self.metadata_planner.plan_metadata(
                notebook,
                context["analysis"]
            )
            context["metadata_plan"] = result
            return {"status": "planned", "metadata_cells": len(result)}
        
        elif tool_name == "inject_metadata":
            result = self.metadata_injector.inject_metadata(
                notebook,
                context["metadata_plan"]
            )
            context["notebook"] = result
            notebook = result
            return {"status": "injected", "cells_updated": len(context["metadata_plan"])}
        
        elif tool_name == "validate_notebook":
            result = self.validator.validate_notebook(notebook)
            context["validation"] = result
            return {
                "status": "validated",
                "valid": result.get("valid", False),
                "errors": len(result.get("errors", [])),
                "warnings": len(result.get("warnings", []))
            }
        
        elif tool_name == "write_notebook":
            self.writer.write(notebook, context["output_path"], backup=True)
            return {"status": "written", "path": context["output_path"]}
        
        else:
            raise ValueError(f"Unknown tool: {tool_name}")
    
    def _create_initial_prompt(
        self,
        state: NotebookState,
        force_regenerate_tests: bool,
        skip_validation: bool
    ) -> str:
        """Create initial prompt for LLM with notebook state"""
        
        state_dict = asdict(state)
        state_json = json.dumps(state_dict, indent=2)
        
        prompt = f"""You are an intelligent notebook processing orchestrator. Your job is to analyze the notebook state and decide which tools to call to transform it into a complete nbgrader assignment.

**Current Notebook State:**
```json
{state_json}
```

**Additional Context:**
- Force regenerate tests: {force_regenerate_tests}
- Skip validation: {skip_validation}

**Your Task:**
Analyze this state and decide which tools to call in sequence to:
1. Generate any missing content (problems, solutions, tests)
2. Format cells properly with markers
3. Add nbgrader metadata
4. Validate the final notebook
5. Write the output file

**Available Tools:** You have access to tools for analyzing content, generating problems/solutions/tests, formatting, adding metadata, validating, and writing output.

**Important Guidelines:**
- Call tools one at a time and wait for results
- Re-analyze the notebook after major changes (like generating tests or formatting)
- Always plan metadata before injecting it
- If the notebook is a teaching notebook (has_teaching_content=true, problem_count=0), you need to generate everything from scratch
- If solutions or tests are incomplete, generate the missing ones
- Always format before adding metadata
- Validate before writing output (unless skip_validation=true)
- Call 'complete_processing' when done

**Think step by step** and decide the first action to take."""
        
        return prompt
    
    def _extract_test_strategy(
        self,
        assignment_plan: Dict[str, Any]
    ) -> Dict[int, Dict[str, Any]]:
        """Extract test strategy from assignment plan"""
        test_strategy = {}
        for idx, problem in enumerate(assignment_plan.get("problems", [])):
            test_strategy[idx] = {
                "learning_objectives": problem.get("learning_objectives", []),
                "key_concepts": problem.get("concepts", []),
                "common_mistakes": problem.get("common_mistakes", []),
                "estimated_difficulty": problem.get("difficulty", "medium"),
                "test_cases_needed": problem.get("test_cases_needed", 5)
            }
        return test_strategy
    
    def _analyze_state(self, notebook_data: Dict[str, Any]) -> NotebookState:
        """Analyze notebook state (same as before)"""
        cells = notebook_data.get("cells", [])
        
        total_cells = len(cells)
        markdown_cells = 0
        code_cells = 0
        problem_count = 0
        solution_count = 0
        test_count = 0
        metadata_cells_count = 0
        
        has_teaching_content = False
        has_examples = False
        has_explanations = False
        solutions_have_markers = False
        tests_have_markers = False
        has_metadata = False
        has_placeholders = False
        
        for cell in cells:
            cell_type = cell.get("cell_type", "")
            source = self._get_cell_source(cell)
            metadata = cell.get("metadata", {})
            
            if cell_type == "markdown":
                markdown_cells += 1
                source_lower = source.lower()
                if any(kw in source_lower for kw in ["problem", "question", "exercise", "task"]):
                    problem_count += 1
                if any(kw in source_lower for kw in Config.TEACHING_KEYWORDS):
                    has_teaching_content = True
                if any(kw in source_lower for kw in ["explanation", "note:", "important:"]):
                    has_explanations = True
            
            elif cell_type == "code":
                code_cells += 1
                if "BEGIN SOLUTION" in source:
                    solution_count += 1
                    solutions_have_markers = True
                elif self._has_implementation(source):
                    solution_count += 1
                
                if "assert " in source:
                    test_count += 1
                    if "BEGIN HIDDEN TESTS" in source:
                        tests_have_markers = True
                
                if any(indicator in source for indicator in Config.EXAMPLE_CODE_INDICATORS):
                    has_examples = True
                
                if "YOUR CODE HERE" in source or "NotImplementedError" in source:
                    has_placeholders = True
                
                if "nbgrader" in metadata:
                    has_metadata = True
                    metadata_cells_count += 1
        
        is_teaching_notebook = (
            has_teaching_content and 
            (has_examples or has_explanations) and 
            problem_count == 0
        )
        
        is_incomplete_assignment = (
            problem_count > 0 and 
            (solution_count < problem_count or test_count < solution_count)
        )
        
        solutions_complete = solution_count >= problem_count if problem_count > 0 else solution_count > 0
        tests_comprehensive = test_count >= solution_count
        
        needs_formatting = (
            (solution_count > 0 and not solutions_have_markers) or
            (test_count > 0 and not tests_have_markers) or
            not has_placeholders
        )
        
        metadata_complete = has_metadata and metadata_cells_count >= (solution_count + test_count)
        
        is_ready_for_metadata = (
            problem_count > 0 and 
            solutions_complete and 
            tests_comprehensive
        )
        
        return NotebookState(
            total_cells=total_cells,
            markdown_cells=markdown_cells,
            code_cells=code_cells,
            problem_count=problem_count,
            solution_count=solution_count,
            test_count=test_count,
            has_teaching_content=has_teaching_content,
            has_examples=has_examples,
            has_explanations=has_explanations,
            solutions_complete=solutions_complete,
            solutions_have_markers=solutions_have_markers,
            tests_comprehensive=tests_comprehensive,
            tests_have_markers=tests_have_markers,
            has_metadata=has_metadata,
            metadata_cells_count=metadata_cells_count,
            metadata_complete=metadata_complete,
            needs_formatting=needs_formatting,
            has_placeholders=has_placeholders,
            is_teaching_notebook=is_teaching_notebook,
            is_incomplete_assignment=is_incomplete_assignment,
            is_ready_for_metadata=is_ready_for_metadata
        )
    
    def _print_state(self, state: NotebookState):
        """Print notebook state"""
        print(f"\n📊 Notebook State:")
        print(f"   ├─ Total cells: {state.total_cells} ({state.markdown_cells}M, {state.code_cells}C)")
        print(f"   ├─ Problems: {state.problem_count}")
        print(f"   ├─ Solutions: {state.solution_count} {'✓' if state.solutions_complete else '✗'}")
        print(f"   ├─ Tests: {state.test_count} {'✓' if state.tests_comprehensive else '✗'}")
        print(f"   ├─ Metadata: {'Yes' if state.has_metadata else 'No'} ({state.metadata_cells_count} cells)")
        print(f"   └─ Type: ", end="")
        
        if state.is_teaching_notebook:
            print("Teaching notebook")
        elif state.is_incomplete_assignment:
            print("Incomplete assignment")
        elif state.is_ready_for_metadata:
            print("Ready for metadata")
        else:
            print("Needs analysis")
    
    def _get_cell_source(self, cell: Dict[str, Any]) -> str:
        """Get cell source as string"""
        source = cell.get("source", "")
        return "".join(source) if isinstance(source, list) else str(source)
    
    def _has_implementation(self, source: str) -> bool:
        """Check if code has real implementation"""
        if not source.strip():
            return False
        has_def = "def " in source or "class " in source
        has_logic = any(kw in source for kw in ["if ", "for ", "while ", "return ", "="])
        is_not_placeholder = "YOUR CODE HERE" not in source and "NotImplementedError" not in source
        return has_def and has_logic and is_not_placeholder
    
    def _log(self, msg: str):
        """Log if debug enabled"""
        if self.debug:
            print(msg)


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) < 2:
        print("Usage: python agentic_planner.py <notebook_path> [output_path]")
        print("\nOptions:")
        print("  --force-tests    Force test regeneration")
        print("  --no-validate    Skip validation")
        print("  --max-iter N     Max iterations (default: 20)")
        sys.exit(1)
    
    notebook_path = sys.argv[1]
    output_path = None
    force_tests = False
    no_validate = False
    max_iter = 20
    
    for i, arg in enumerate(sys.argv[2:], 2):
        if arg == "--force-tests":
            force_tests = True
        elif arg == "--no-validate":
            no_validate = True
        elif arg == "--max-iter":
            max_iter = int(sys.argv[i + 1])
        elif not arg.startswith("--") and not sys.argv[i-1].startswith("--max-iter"):
            output_path = arg
    
    try:
        planner = PlannerAgent(validate=not no_validate, max_iterations=max_iter)
        result = planner.process_notebook(
            notebook_path,
            output_path,
            force_regenerate_tests=force_tests
        )
        
        if result["success"]:
            print(f"\n✅ Success!")
            sys.exit(0)
        else:
            print(f"\n❌ Failed: {result.get('error')}")
            sys.exit(1)
            
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)