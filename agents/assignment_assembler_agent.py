"""
Assignment Assembler Agent
Assembles all generated components into a complete assignment notebook.
Mostly rule-based with optional LLM for intro polish.
"""

import json
import nbformat
from typing import Dict, List, Any, Optional
from datetime import datetime
from groq import Groq

from config import Config
from core.notebook_parser import NotebookParser


class AssignmentAssemblerAgent:
    """
    Assembles generated components into a complete assignment notebook
    
    Combines:
    - Assignment metadata and intro
    - Problem statements (markdown)
    - Solution placeholders (code)
    - Reference solutions (code)
    - Test placeholders (code)
    
    Process:
    1. Create intro markdown cells
    2. For each problem:
       - Problem statement (markdown)
       - Solution cell (code with placeholder)
       - Test cell (code with placeholder)
    3. Validate structure
    4. Write notebook
    
    Mostly rule-based - optional LLM for intro polish only
    """
    
    def __init__(self, api_key: Optional[str] = None, use_llm_for_intro: bool = False):
        """
        Initialize the Assignment Assembler Agent
        
        Args:
            api_key: Optional Groq API key (uses Config if not provided)
            use_llm_for_intro: Whether to use LLM to polish intro (default: False)
        """
        Config.validate()
        
        self.use_llm_for_intro = use_llm_for_intro
        
        if self.use_llm_for_intro:
            self.client = Groq(api_key=api_key or Config.GROQ_API_KEY)
            self.model = Config.GROQ_MODEL_NAME
        
        self.parser = NotebookParser()
        self.debug = Config.DEBUG
        
        self._log("📦 AssignmentAssemblerAgent initialized")
        self._log(f"   Mode: {'LLM-enhanced intro' if use_llm_for_intro else 'Template-based (no LLM)'}")
    
    def assemble(
        self,
        assignment_plan: Dict[str, Any],
        problems: List[Dict[str, Any]],
        solutions: List[Dict[str, Any]],
        content_map: Dict[str, Any],
        output_path: str
    ) -> Dict[str, Any]:
        """
        Assemble all components into a complete assignment notebook
        
        Args:
            assignment_plan: Assignment plan with metadata
            problems: List of generated problems
            solutions: List of reference solutions
            content_map: Original learning content map
            output_path: Where to save the notebook
            
        Returns:
            Assembly report with statistics
        """
        self._log("\n" + "=" * 70)
        self._log("📦 ASSEMBLING ASSIGNMENT NOTEBOOK")
        self._log("=" * 70)
        
        # Step 1: Create notebook structure
        self._log("\n   Step 1: Creating notebook structure...")
        nb = nbformat.v4.new_notebook()
        
        # Step 2: Create intro cells
        self._log("   Step 2: Creating introduction...")
        intro_cells = self._create_intro_cells(assignment_plan, content_map)
        nb.cells.extend(intro_cells)
        
        # Step 3: Map solutions by problem number
        solutions_map = {sol["problem_number"]: sol for sol in solutions}
        
        # Step 4: Create cells for each problem
        self._log(f"   Step 3: Creating cells for {len(problems)} problems...")
        
        for i, problem in enumerate(problems, 1):
            self._log(f"      Processing problem {i}...")
            
            problem_num = problem["problem_number"]
            solution = solutions_map.get(problem_num, {})
            
            # Create problem cells
            problem_cells = self._create_problem_cells(problem, solution)
            nb.cells.extend(problem_cells)
        
        # Step 5: Validate structure
        self._log("   Step 4: Validating notebook structure...")
        validation = self._validate_notebook_structure(nb, problems)
        
        # Step 6: Write notebook
        self._log(f"   Step 5: Writing notebook to {output_path}...")
        with open(output_path, 'w', encoding='utf-8') as f:
            nbformat.write(nb, f)
        
        # Step 7: Generate report
        report = {
            "output_path": output_path,
            "total_cells": len(nb.cells),
            "total_problems": len(problems),
            "markdown_cells": sum(1 for c in nb.cells if c.cell_type == "markdown"),
            "code_cells": sum(1 for c in nb.cells if c.cell_type == "code"),
            "validation": validation,
            "timestamp": datetime.now().isoformat()
        }
        
        self._log("\n" + "=" * 70)
        self._log("✅ ASSEMBLY COMPLETE")
        self._log(f"   Total cells: {report['total_cells']}")
        self._log(f"   Problems: {report['total_problems']}")
        self._log(f"   Notebook saved: {output_path}")
        self._log("=" * 70)
        
        return report
    
    def _create_intro_cells(
        self,
        assignment_plan: Dict[str, Any],
        content_map: Dict[str, Any]
    ) -> List[nbformat.NotebookNode]:
        """Create introduction cells for the assignment"""
        
        metadata = assignment_plan.get("assignment_metadata", {})
        
        # Generate intro markdown
        if self.use_llm_for_intro:
            intro_md = self._generate_intro_with_llm(metadata, content_map)
        else:
            intro_md = self._generate_intro_template(metadata, content_map)
        
        # Create cells
        cells = []
        
        # Title cell
        title = metadata.get("title", "Programming Assignment")
        title_cell = nbformat.v4.new_markdown_cell(f"# {title}\n")
        cells.append(title_cell)
        
        # Intro cell
        intro_cell = nbformat.v4.new_markdown_cell(intro_md)
        cells.append(intro_cell)
        
        # Instructions cell
        instructions = self._create_instructions()
        instructions_cell = nbformat.v4.new_markdown_cell(instructions)
        cells.append(instructions_cell)
        
        return cells
    
    def _generate_intro_template(
        self,
        metadata: Dict[str, Any],
        content_map: Dict[str, Any]
    ) -> str:
        """Generate introduction using template (no LLM)"""
        
        parts = []
        
        # Overview
        parts.append("## Assignment Overview\n")
        
        difficulty = metadata.get("difficulty_level", "intermediate")
        total_points = metadata.get("total_points", 0)
        estimated_time = metadata.get("estimated_time", "unknown")
        
        parts.append(f"**Difficulty Level:** {difficulty.capitalize()}  ")
        parts.append(f"**Total Points:** {total_points}  ")
        parts.append(f"**Estimated Time:** {estimated_time}\n")
        
        # Topics covered
        topics = content_map.get("topics", [])
        if topics:
            parts.append("### Topics Covered\n")
            parts.append("This assignment covers the following topics:\n")
            for topic in topics:
                parts.append(f"- {topic}")
            parts.append("")
        
        # Learning objectives
        objectives = content_map.get("learning_objectives", [])
        if objectives:
            parts.append("### Learning Objectives\n")
            parts.append("By completing this assignment, you will:\n")
            for obj in objectives[:5]:  # Show first 5
                parts.append(f"- {obj}")
            parts.append("")
        
        return "\n".join(parts)
    
    def _generate_intro_with_llm(
        self,
        metadata: Dict[str, Any],
        content_map: Dict[str, Any]
    ) -> str:
        """Generate polished introduction using LLM"""
        
        # Build context
        context = {
            "title": metadata.get("title", "Programming Assignment"),
            "difficulty": metadata.get("difficulty_level", "intermediate"),
            "points": metadata.get("total_points", 0),
            "time": metadata.get("estimated_time", "unknown"),
            "topics": content_map.get("topics", []),
            "objectives": content_map.get("learning_objectives", [])
        }
        
        prompt = f"""Create a brief, engaging introduction for a programming assignment with these details:

{json.dumps(context, indent=2)}

Write 2-3 paragraphs that:
1. Introduce the assignment topic
2. Explain what students will learn
3. Set expectations for difficulty and time

Keep it concise, encouraging, and professional. Return ONLY the markdown text."""
        
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "You are an expert at writing clear, engaging assignment introductions."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.7,
                max_tokens=500
            )
            
            intro = response.choices[0].message.content.strip()
            
            # Add metadata section
            metadata_section = f"\n\n**Difficulty:** {context['difficulty'].capitalize()}  \n"
            metadata_section += f"**Total Points:** {context['points']}  \n"
            metadata_section += f"**Estimated Time:** {context['time']}\n"
            
            return intro + metadata_section
            
        except Exception as e:
            self._log(f"      ⚠️  LLM intro generation failed: {e}")
            self._log("      Falling back to template...")
            return self._generate_intro_template(metadata, content_map)
    
    def _create_instructions(self) -> str:
        """Create general instructions cell"""
        
        instructions = """## Instructions

### How to Complete This Assignment

1. **Read each problem carefully** - Understand the requirements before coding
2. **Write your solution** in the designated code cells
3. **Test your code** - Run the visible test cells to check your work
4. **Do not modify** test cells or problem statements
5. **Submit your completed notebook** when all problems are solved

### Coding Guidelines

- Write clean, readable code with proper indentation
- Add comments to explain your logic
- Use meaningful variable names
- Handle edge cases appropriately
- Follow Python best practices (PEP 8)

### Grading

- Each problem has a point value indicated in its header
- Visible tests help you verify basic functionality
- Hidden tests will assess edge cases and full correctness
- Partial credit may be awarded for partially correct solutions

**Good luck!** 🚀
"""
        return instructions
    
    def _create_problem_cells(
        self,
        problem: Dict[str, Any],
        solution: Dict[str, Any]
    ) -> List[nbformat.NotebookNode]:
        """Create cells for a single problem (INSTRUCTOR VERSION)"""
        
        cells = []
        
        # 1. Problem statement header (markdown)
        problem_header = self._create_problem_header(problem)
        header_cell = nbformat.v4.new_markdown_cell(problem_header)
        cells.append(header_cell)
        
        # 2. Problem description (markdown)
        problem_description = self._create_problem_description(problem)
        desc_cell = nbformat.v4.new_markdown_cell(problem_description)
        cells.append(desc_cell)
        
        # 3. Solution cell with BEGIN/END SOLUTION markers (INSTRUCTOR VERSION)
        solution_code = self._create_instructor_solution(problem, solution)
        solution_cell = nbformat.v4.new_code_cell(solution_code)
        cells.append(solution_cell)
        
        return cells
    
    def _create_problem_header(self, problem: Dict[str, Any]) -> str:
        """Create problem header in instructor format"""
        
        problem_num = problem.get("problem_number", 1)
        title = problem.get("title", f"Problem {problem_num}")
        points = problem.get("points", 5)
        
        header = f"""## **Exercise {problem_num}: {title}**

---

<b><div style="text-align: right">[POINTS: {points:02d}]</div></b>"""
        
        return header
    
#     def _create_problem_description(self, problem: Dict[str, Any]) -> str:
#         """Create problem description from markdown (clean version)"""
        
#         markdown = problem.get("markdown", "")
        
#         # Extract just the description part (remove title, examples section, etc.)
#         lines = markdown.split('\n')
#         description_lines = []
        
#         in_description = False
#         for line in lines:
#             # Skip title lines
#             if line.startswith('# ') or line.startswith('## Problem'):
#                 continue
            
#             # Start collecting after "## Requirements" or main description
#             if line.startswith('## Requirements') or line.startswith('## Description'):
#                 in_description = True
#                 continue
            
#             # Stop at Examples section
#             if line.startswith('## Examples') or line.startswith('### Example'):
#                 break
            
#             # Stop at Hints section
#             if line.startswith('## Hints'):
#                 break
            
#             # Collect description lines
#             if in_description or (not line.startswith('#') and line.strip()):
#                 description_lines.append(line)
        
#         # If no description found, use first paragraph
#         if not description_lines:
#             for line in lines:
#                 if line.strip() and not line.startswith('#'):
#                     description_lines.append(line)
#                 elif description_lines and line.startswith('#'):
#                     break
        
#         description = '\n'.join(description_lines).strip()
        
#         # If still empty, create generic description
#         if not description:
#             title = problem.get("title", "Problem")
#             description = f"Complete the implementation for {title}."
        
#         return description
    
#     def _create_instructor_solution(
#         self,
#         problem: Dict[str, Any],
#         solution: Dict[str, Any]
#     ) -> str:
#         """Create instructor solution with BEGIN/END SOLUTION markers"""
        
#         problem_num = problem.get("problem_number", 1)
#         solution_code = solution.get("code", "")
        
#         # Extract just the function body (remove imports and docstring if present)
#         code_lines = solution_code.split('\n')
        
#         # Find function definition
#         func_start = -1
#         for i, line in enumerate(code_lines):
#             if line.strip().startswith('def '):
#                 func_start = i
#                 break
        
#         if func_start == -1:
#             # No function found, use entire code
#             clean_code = solution_code.strip()
#         else:
#             # Get function and its body
#             clean_code = '\n'.join(code_lines[func_start:]).strip()
        
#         # Create task header comment
#         task_header = f"### Ex-{problem_num}-Task-1\n\n"
        
#         # Create instructor version with markers
#         instructor_code = f"""{task_header}### BEGIN SOLUTION
# {clean_code}
# ### END SOLUTION"""
        
        # return instructor_code
    
    def _create_instructor_solution(
    self,
    problem: Dict[str, Any],
    solution: Dict[str, Any]
) -> str:
        """Create instructor solution with BEGIN/END SOLUTION markers"""
        
        problem_num = problem.get("problem_number", 1)
        solution_code = solution.get("code", "")
        
        solution_code = solution_code.strip()
        if solution_code.endswith('",'):
            solution_code = solution_code[:-2].strip()
        if solution_code.endswith('}"'):
            solution_code = solution_code[:-2].strip()
        if solution_code.endswith('"'):
            solution_code = solution_code[:-1].strip()
        if solution_code.endswith('}'):
            solution_code = solution_code[:-1].strip()
        
        # Split into lines
        code_lines = solution_code.split('\n')
        
        # Find the function definition
        function_def = None
        func_start_idx = -1
        
        for i, line in enumerate(code_lines):
            stripped = line.strip()
            if stripped.startswith('def '):
                function_def = line  # Keep original line with indentation
                func_start_idx = i
                break
        
        if function_def is None:
            # No function found, use entire code as solution
            clean_code = solution_code
            return f"### Ex-{problem_num}-Task-1\n\n### BEGIN SOLUTION\n{clean_code}\n### END SOLUTION"
        
        # Extract implementation lines (everything after function definition)
        impl_lines = code_lines[func_start_idx + 1:]
        
        # Filter out lines that have 'explanation' AND contain '}' or '"' or '", }'
        filtered_impl_lines = []
        for line in impl_lines:
            line_lower = line.lower()
            has_explanation = 'explanation' in line_lower
            has_problem_chars = any(char in line for char in ['}', '"', '",', '", }'])
            
            if not (has_explanation and has_problem_chars):
                filtered_impl_lines.append(line)
        
        # Clean up implementation - remove leading/trailing empty lines
        while filtered_impl_lines and not filtered_impl_lines[0].strip():
            filtered_impl_lines.pop(0)
        while filtered_impl_lines and not filtered_impl_lines[-1].strip():
            filtered_impl_lines.pop(-1)
        
        # Get proper indentation from function definition
        func_indent = len(function_def) - len(function_def.lstrip())
        indent_str = " " * func_indent
        
        # Ensure all implementation lines have proper indentation relative to function
        normalized_impl_lines = []
        for line in filtered_impl_lines:
            if line.strip():  # Non-empty line
                current_indent = len(line) - len(line.lstrip())
                if current_indent < func_indent:
                    # Add missing indentation
                    line = indent_str + line.lstrip()
            normalized_impl_lines.append(line)
        
        implementation = '\n'.join(normalized_impl_lines).rstrip()
        
        # Format final code with proper indentation
        task_header = f"### Ex-{problem_num}-Task-1"
        
        instructor_code = f"{task_header}\n\n{function_def}\n{indent_str}### BEGIN SOLUTION\n{implementation}\n{indent_str}### END SOLUTION"
        
        return instructor_code
    
    def _create_solution_placeholder(
        self,
        problem: Dict[str, Any],
        solution: Dict[str, Any]
    ) -> str:
        """DEPRECATED - Use _create_instructor_solution instead"""
        return self._create_instructor_solution(problem, solution)
    
    def _create_test_placeholder(self, problem: Dict[str, Any]) -> str:
        """DEPRECATED - No test cells in instructor version"""
        return ""
    
    def _validate_notebook_structure(
        self,
        nb: nbformat.NotebookNode,
        problems: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Validate the assembled notebook structure"""
        
        validation = {
            "valid": True,
            "errors": [],
            "warnings": [],
            "cell_counts": {
                "markdown": 0,
                "code": 0
            }
        }
        
        # Count cells
        for cell in nb.cells:
            if cell.cell_type == "markdown":
                validation["cell_counts"]["markdown"] += 1
            elif cell.cell_type == "code":
                validation["cell_counts"]["code"] += 1
        
        # Check minimum structure
        if validation["cell_counts"]["markdown"] < 3:
            validation["warnings"].append("Expected at least 3 markdown cells (title, intro, instructions)")
        
        # For instructor version: 2 markdown + 1 code per problem
        expected_markdown = len(problems) * 2  # header + description per problem
        expected_code = len(problems)  # solution per problem
        
        if validation["cell_counts"]["code"] < expected_code:
            validation["warnings"].append(f"Expected at least {expected_code} code cells ({len(problems)} problems)")
        
        # Check for solution markers
        solution_markers = 0
        for cell in nb.cells:
            if cell.cell_type == "code":
                source = cell.source
                if "BEGIN SOLUTION" in source and "END SOLUTION" in source:
                    solution_markers += 1
        
        if solution_markers < len(problems):
            validation["warnings"].append(f"Expected {len(problems)} solution markers, found {solution_markers}")
        
        # Set overall validity
        validation["valid"] = len(validation["errors"]) == 0
        
        return validation
    
    def print_assembly_report(self, report: Dict[str, Any]):
        """Pretty print assembly report"""
        
        print("\n" + "=" * 70)
        print("ASSEMBLY REPORT")
        print("=" * 70)
        
        print(f"\n📊 STATISTICS:")
        print(f"   Output: {report['output_path']}")
        print(f"   Total Cells: {report['total_cells']}")
        print(f"   Markdown Cells: {report['markdown_cells']}")
        print(f"   Code Cells: {report['code_cells']}")
        print(f"   Problems: {report['total_problems']}")
        
        validation = report["validation"]
        
        print(f"\n✅ VALIDATION:")
        print(f"   Status: {'PASS' if validation['valid'] else 'FAIL'}")
        
        if validation.get("errors"):
            print(f"\n   Errors:")
            for error in validation["errors"]:
                print(f"      ❌ {error}")
        
        if validation.get("warnings"):
            print(f"\n   Warnings:")
            for warning in validation["warnings"]:
                print(f"      ⚠️  {warning}")
        
        print(f"\n   Cell Counts:")
        print(f"      Markdown: {validation['cell_counts']['markdown']}")
        print(f"      Code: {validation['cell_counts']['code']}")
        
        print(f"\n📅 Timestamp: {report['timestamp']}")
        
        print("\n" + "=" * 70)
    
    def save_assembly_report(self, report: Dict[str, Any], output_path: str):
        """Save assembly report to JSON"""
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=2, ensure_ascii=False)
        
        self._log(f"   💾 Assembly report saved: {output_path}")
    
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
        print("Usage: python assignment_assembler_agent.py <assignment_plan.json> <problems.json> <solutions.json> <content_map.json> [output.ipynb]")
        print("\nOr chain from previous agents:")
        print("  python learning_analyzer_agent.py notebook.ipynb")
        print("  python assignment_planner_agent.py notebook_content_map.json")
        print("  python problem_generator_agent.py notebook_assignment_plan.json notebook_content_map.json")
        print("  python solution_generator_agent.py notebook_problems.json notebook_assignment_plan.json")
        print("  python assignment_assembler_agent.py notebook_assignment_plan.json notebook_problems.json notebook_solutions.json notebook_content_map.json")
        sys.exit(1)
    
    assignment_plan_path = sys.argv[1]
    problems_path = sys.argv[2]
    solutions_path = sys.argv[3]
    content_map_path = sys.argv[4]
    output_path = sys.argv[5] if len(sys.argv) > 5 else "assembled_assignment.ipynb"
    
    try:
        # Load all inputs
        with open(assignment_plan_path, 'r') as f:
            assignment_plan = json.load(f)
        print(f"✅ Loaded assignment plan from: {assignment_plan_path}")
        
        with open(problems_path, 'r') as f:
            problems = json.load(f)
        print(f"✅ Loaded problems from: {problems_path}")
        
        with open(solutions_path, 'r') as f:
            solutions = json.load(f)
        print(f"✅ Loaded solutions from: {solutions_path}")
        
        with open(content_map_path, 'r') as f:
            content_map = json.load(f)
        print(f"✅ Loaded content map from: {content_map_path}")
        
        # Initialize assembler (without LLM for speed)
        assembler = AssignmentAssemblerAgent(use_llm_for_intro=False)
        
        # Assemble notebook
        report = assembler.assemble(
            assignment_plan=assignment_plan,
            problems=problems,
            solutions=solutions,
            content_map=content_map,
            output_path=output_path
        )
        
        # Print report
        assembler.print_assembly_report(report)
        
        # Save report
        report_path = output_path.replace(".ipynb", "_assembly_report.json")
        assembler.save_assembly_report(report, report_path)
        
        print(f"\n✅ Assembly complete!")
        print(f"   Notebook: {output_path}")
        print(f"   Report: {report_path}")
        
    except FileNotFoundError as e:
        print(f"❌ Error: File not found - {e}")
        sys.exit(1)
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)