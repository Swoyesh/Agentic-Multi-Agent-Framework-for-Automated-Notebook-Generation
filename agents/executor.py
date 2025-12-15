# agents/executor.py
"""
Executor - Runs tools in planned order with robust error handling
Updated to work with LLM-only planner and improved analyzer
"""
import time
from typing import Dict, List, Any, Optional
from utils.tool_functions import (
    analyze_learning_notebook,
    assignment_plan_generation,
    generate_problems,
    solution_generator,
    solution_validator,
    enhanced_test_planner,
    assignment_assembler,
    test_generator,
    format_notebook,
    metadata_planner_injector,
    notebook_validator,
    create_notebook,
    analyze_notebook,
    testing_generation
)


class ExecutionError(Exception):
    """Custom exception for execution errors."""
    pass


class Executor:
    """
    Executes planned tools with dependency checking and error handling.
    """
    
    def __init__(self, context: Dict):
        """
        Initialize executor with context.
        
        Args:
            context: Dictionary with notebook_data, analysis, inspection, paths
        """
        self.context = context
        self.execution_stats = {
            "success_count": 0,
            "failed_count": 0,
            "skipped_count": 0,
            "warning_count": 0,
            "total": 0,
            "total_duration": 0.0
        }
    
    def execute_plan(self, plan: List[str]) -> Dict[str, Any]:
        """
        Execute all tools in the plan sequentially.
        
        Args:
            plan: List of tool names to execute
            
        Returns:
            Dictionary with execution results
        """
        print(f"\nExecuting {len(plan)} steps...\n")
        
        results = []
        self.execution_stats["total"] = len(plan)
        start_time = time.time()
        
        for i, tool in enumerate(plan, 1):
            print(f"[{i}/{len(plan)}] → {tool}")
            
            step_start = time.time()
            
            try:
                # Validate dependencies before executing
                self._validate_dependencies(tool)
                
                # Execute tool
                result = self._run_tool(tool)
                
                step_duration = time.time() - step_start
                
                # Check if result has warnings
                if isinstance(result, dict) and result.get("warning"):
                    print(f"   {result.get('message', f'Success with warnings \n Time taken: {step_duration:.2f}')}")
                    results.append({
                        "tool": tool,
                        "status": "warning",
                        "result": result.get('message', ''),
                        "warning": result.get('warning', ''),
                        "duration": step_duration
                    })
                    self.execution_stats["warning_count"] += 1
                    self.execution_stats["success_count"] += 1
                else:
                    print(f"   Success \n Time taken: {step_duration:.2f}")
                    results.append({
                        "tool": tool,
                        "status": "success",
                        "result": result if isinstance(result, str) else str(result),
                        "duration": step_duration
                    })
                    self.execution_stats["success_count"] += 1
                
            except KeyError as e:
                # Missing prerequisite in context
                step_duration = time.time() - step_start
                error_msg = str(e).strip("'")
                
                print(f"   Failed: {error_msg}")
                
                results.append({
                    "tool": tool,
                    "status": "failed",
                    "error": error_msg,
                    "duration": step_duration
                })
                self.execution_stats["failed_count"] += 1
                
                # Check if this is a critical failure
                if self._is_critical_tool(tool):
                    print(f"\n❌ Critical tool '{tool}' failed. Stopping execution.")
                    break
            
            except ExecutionError as e:
                # Execution-specific error
                step_duration = time.time() - step_start
                
                print(f"   Failed: {e}")
                
                results.append({
                    "tool": tool,
                    "status": "failed",
                    "error": str(e),
                    "duration": step_duration
                })
                self.execution_stats["failed_count"] += 1
                
                if self._is_critical_tool(tool):
                    print(f"\n❌ Critical tool '{tool}' failed. Stopping execution.")
                    break
            
            except Exception as e:
                # Unexpected error
                step_duration = time.time() - step_start
                
                print(f"   Failed: {e}")
                
                results.append({
                    "tool": tool,
                    "status": "failed",
                    "error": str(e),
                    "duration": step_duration
                })
                self.execution_stats["failed_count"] += 1
                
                # Always stop on unexpected errors
                print(f"\n❌ Unexpected error in '{tool}'. Stopping execution.")
                if hasattr(e, '__traceback__'):
                    import traceback
                    traceback.print_exc()
                break
        
        self.execution_stats["total_duration"] = time.time() - start_time
        
        return {
            "status": "completed",
            "results": results,
            **self.execution_stats
        }
    
    def _validate_dependencies(self, tool: str) -> None:
        """
        Validate that required context exists for tool.
        
        Args:
            tool: Tool name
            
        Raises:
            KeyError: If required context missing
        """
        ctx = self.context
        
        # Define dependencies
        dependencies = {
            "assignment_plan_generation": ["content_map"],
            "generate_problems": ["assignment_plan", "content_map"],
            "solution_generator": ["problems"],
            "solution_validator": ["solutions", "problems"],
            "enhanced_test_planner": ["problems", "solutions"],
            "assignment_assembler": ["assignment_plan", "problems", "solutions"],
            "test_generator": ["notebook_data", "analysis"],
            "format_notebook": ["notebook_data", "analysis"],
            "metadata_planner_injector": ["notebook_data", "analysis"],
            "notebook_validator": ["notebook_data"],
            "create_notebook": ["notebook_data", "output_path"],
        }
        
        required = dependencies.get(tool, [])
        
        for dep in required:
            if dep not in ctx:
                raise KeyError(
                    f"'{dep}' - Required by {tool}. "
                    f"Previous tool likely failed or was skipped."
                )
    
    def _is_critical_tool(self, tool: str) -> bool:
        """
        Check if tool is critical (failure should stop execution).
        
        Args:
            tool: Tool name
            
        Returns:
            True if critical
        """
        critical_tools = {
            "analyze_learning_notebook",
            "assignment_plan_generation",
            "generate_problems",
            "solution_generator",
            "assignment_assembler",
        }
        
        return tool in critical_tools
    
    def _run_tool(self, name: str) -> Any:
        """
        Execute a single tool and update context.
        
        Args:
            name: Tool name
            
        Returns:
            Tool result (string or dict)
            
        Raises:
            ExecutionError: If tool execution fails
            KeyError: If required context missing
        """
        ctx = self.context
        
        # ==================== ANALYSIS ====================
        
        if name == "analyze_learning_notebook":
            result = analyze_learning_notebook(ctx["input_path"])
            ctx["content_map"] = result
            return "Topics extracted from learning material"
        
        # ==================== PLANNING ====================
        
        elif name == "assignment_plan_generation":
            result = assignment_plan_generation(ctx["content_map"])
            ctx["assignment_plan"] = result
            return "Assignment structure planned"
        
        elif name == "enhanced_test_planner":
            result = enhanced_test_planner(
                ctx["problems"],
                ctx["assignment_plan"],
                ctx["solutions"],
                ctx.get("content_map")
            )
            ctx["test_strategies"] = result
            return "Test strategies created"
        
        # ==================== GENERATION ====================
        
        elif name == "generate_problems":
            result = generate_problems(ctx["assignment_plan"], ctx["content_map"])
            ctx["problems"] = result
            return "Problems generated"
        
        elif name == "solution_generator":
            result = solution_generator(ctx["problems"], ctx["assignment_plan"])
            ctx["solutions"] = result
            return "Solutions generated"
        
        elif name == "test_generator":
            result = test_generator(
                ctx["notebook_data"],
                ctx["analysis"],
                ctx.get("test_strategies")
            )
            print(f"\nNotebookData:\n{result}\n")
            ctx["notebook_data"] = result
            analysis = analyze_notebook(ctx["notebook_data"])
            analysis_for_cell = analysis["cells"]
            print(f"\nAnalysis:\n{analysis}\n")
            ctx['analysis'] = analysis_for_cell
            return "Tests generated"
        
        # ==================== VALIDATION ====================
        
        elif name == "solution_validator":
            report = solution_validator(ctx["solutions"], ctx["problems"])
            ctx["validation_report"] = report
            
            # Return warning if validation found issues
            if isinstance(report, dict) and report.get("valid_count", 0) == 0:
                return {
                    "message": "Validation completed",
                    "warning": "No solutions passed validation"
                }
            return report
        
        elif name == "notebook_validator":
            report = notebook_validator(ctx["notebook_data"])
            ctx["validation_report"] = report
            
            # Check for critical validation errors
            if isinstance(report, dict):
                errors = report.get("errors", [])
                if errors and len(errors) > 3:
                    return {
                        "message": "Validation completed",
                        "warning": f"Found {len(errors)} validation issues"
                    }
            
            return report
        
        # ==================== ASSEMBLY ====================
        
        elif name == "assignment_assembler":
            result = assignment_assembler(
                ctx["assignment_plan"],
                ctx["problems"],
                ctx["solutions"],
                ctx["content_map"],
                ctx["output_path"]
            )
            ctx["notebook_data"] = result
            return "Assignment assembled into notebook"
        
        # ==================== FORMATTING ====================
        
        elif name == "format_notebook":
            result = format_notebook(ctx["notebook_data"], ctx["analysis"])
            ctx["notebook_data"] = result
            return "Notebook formatting cleaned"
        
        # ==================== METADATA ====================
        
        elif name == "metadata_planner_injector":
            result = metadata_planner_injector(ctx["notebook_data"], ctx["analysis"])
            ctx["notebook_data"] = result
            return "nbgrader metadata injected"
        
        # ==================== OUTPUT ====================
        
        elif name == "create_notebook":
            # Check if output already exists
            from pathlib import Path
            output_path = Path(ctx["output_path"])
            
            create_notebook(ctx["notebook_data"], ctx["output_path"], backup=True)
            
            return f"Final notebook written → {ctx['output_path']}"
        
        # ==================== TESTING ====================

        elif name == "testing_generation":
            test_result = testing_generation(ctx['notebook_data'], ctx['analysis'])
            ctx["test_generation_results"] = test_result
            return test_result
        
        # ==================== UNKNOWN ====================
        
        else:
            raise ExecutionError(
                f"Unknown tool: '{name}'. "
                f"This indicates a bug in the planner."
            )
    
    def get_stats(self) -> Dict[str, Any]:
        """Get execution statistics."""
        return self.execution_stats.copy()
    
