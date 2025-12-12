"""
Planner Orchestration - Intelligent Notebook Processing CLI
Analyzes notebook → Generates LLM plan → Executes tools
Fully integrated with improved AnalyzerAgent, LLM-Only PlannerAgent, and robust Executor
"""
import sys
import argparse
from pathlib import Path
from typing import NoReturn
from dotenv import load_dotenv

# Setup
ROOT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT_DIR))
load_dotenv()

from agents.planner_agent import PlannerAgent
from agents.executor import Executor
from config import Config


class Colors:
    """ANSI color codes for beautiful terminal output."""
    HEADER = '\033[95m'
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    RED = '\033[91m'
    BOLD = '\033[1m'
    UNDERLINE = '\033[4m'
    DIM = '\033[2m'
    END = '\033[0m'

    @classmethod
    def disable(cls):
        """Disable colors for non-TTY environments."""
        for attr in dir(cls):
            if not attr.startswith('_') and attr.isupper() and attr not in ['disable']:
                setattr(cls, attr, '')


def print_banner(title: str, width: int = 70, char: str = "=") -> None:
    """Print a formatted banner."""
    print("\n" + char * width)
    print(f"{Colors.BOLD}{title}{Colors.END}")
    print(char * width)


def print_section(title: str) -> None:
    """Print a section header."""
    print(f"\n{Colors.BOLD}{Colors.CYAN}{title}{Colors.END}")


def print_error(message: str, exit_code: int = 1) -> NoReturn:
    """Print error message and exit."""
    print(f"\n{Colors.RED}{Colors.BOLD}✗ Error:{Colors.END} {message}", file=sys.stderr)
    sys.exit(exit_code)


def print_success(message: str) -> None:
    """Print success message."""
    print(f"{Colors.GREEN}✓{Colors.END} {message}")


def print_warning(message: str) -> None:
    """Print warning message."""
    print(f"{Colors.YELLOW}⚠{Colors.END} {message}")


def print_info(message: str) -> None:
    """Print info message."""
    print(f"{Colors.CYAN}ℹ{Colors.END} {message}")


def validate_environment() -> None:
    """Validate configuration and environment."""
    try:
        Config.validate()
    except ValueError as e:
        print_error(
            f"Configuration error: {e}\n\n"
            f"Please ensure your .env file contains:\n"
            f"  GROQ_API_KEY=your_api_key_here\n"
            f"  GROQ_MODEL_NAME=llama-3.3-70b-versatile"
        )


def validate_input_file(input_path: Path) -> None:
    """Validate input file exists and is a Jupyter notebook."""
    if not input_path.exists():
        print_error(f"File not found: {input_path}")
    
    if input_path.suffix.lower() != '.ipynb':
        print_warning(f"Expected .ipynb file, got {input_path.suffix}")
        response = input("Continue anyway? (y/n): ")
        if response.lower() != 'y':
            print("Aborted by user")
            sys.exit(0)


def create_parser() -> argparse.ArgumentParser:
    """Create and configure argument parser."""
    parser = argparse.ArgumentParser(
        description="🤖 LLM-Driven nbgrader Notebook Generator",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=f"""
{Colors.BOLD}INTELLIGENT LLM-BASED PROCESSING:{Colors.END}
  1. Deep analysis with AnalyzerAgent (LLM-powered)
  2. Dynamic plan generation with PlannerAgent (LLM-only)
  3. Robust execution with dependency checking
  4. Produces nbgrader-ready notebook

{Colors.BOLD}KEY FEATURES:{Colors.END}
  • Pure LLM planning - adapts to any notebook state
  • Smart solution detection (complete vs placeholders)
  • Only generates what's needed (no redundant steps)
  • Robust error handling with clear messages
  • Automatic backup of existing files

{Colors.BOLD}EXAMPLES:{Colors.END}
  {Colors.DIM}# Process pure learning material{Colors.END}
  %(prog)s lesson.ipynb

  {Colors.DIM}# Process notebook with custom output{Colors.END}
  %(prog)s assignment.ipynb -o intermediate/ -fo final.ipynb

  {Colors.DIM}# Process with only final output specified{Colors.END}
  %(prog)s assignment.ipynb -fo final.ipynb

  {Colors.DIM}# Show execution plan without running{Colors.END}
  %(prog)s notebook.ipynb --dry-run

  {Colors.DIM}# Debug mode with detailed logs{Colors.END}
  %(prog)s notebook.ipynb --debug

{Colors.BOLD}QUALITY CHECKS:{Colors.END}
  ✓ Problem structure and completeness
  ✓ Solution coverage (real code vs placeholders)
  ✓ Test sophistication and coverage
  ✓ Metadata completeness and validity
  ✓ Formatting consistency

{Colors.BOLD}PLANNING INTELLIGENCE:{Colors.END}
  • Detects complete-but-unmarked solutions → only formats
  • Detects placeholder solutions → regenerates
  • Skips unnecessary steps based on analysis
  • Respects tool dependencies automatically
        """.strip()
    )
    
    parser.add_argument(
        "input_notebook",
        help="Input .ipynb file path"
    )
    
    parser.add_argument(
        "-o", "--output",
        dest="output",
        metavar="PATH",
        help="Intermediate output path (default: <input>_intermediate.ipynb)"
    )
    
    parser.add_argument(
        "-fo", "--final_output",
        dest="final_output",
        metavar="PATH",
        help="Final output notebook path (default: <input>_nbgrader.ipynb)"
    )
    
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Enable detailed logging and stack traces"
    )
    
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show execution plan without running it"
    )
    
    parser.add_argument(
        "--no-color",
        action="store_true",
        help="Disable colored output (for non-TTY environments)"
    )
    
    parser.add_argument(
        "--show-analysis",
        action="store_true",
        help="Show detailed quality analysis results"
    )
    
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Show detailed progress information"
    )
    
    return parser


def display_quality_analysis(inspection: dict, verbose: bool = False) -> None:
    """Display quality analysis in a formatted way."""
    print_section("📊 QUALITY ANALYSIS")
    
    problems = inspection.get("problems", {})
    solutions = inspection.get("solutions", {})
    tests = inspection.get("tests", {})
    metadata = inspection.get("metadata", {})
    formatting = inspection.get("formatting", {})
    overall = inspection.get("overall", {})
    
    # Component summary
    components = [
        ("Problems", problems.get("count", 0), problems.get("quality", "unknown")),
        ("Solutions", f"{solutions.get('coverage', 0)}%", solutions.get("quality", "unknown")),
        ("Tests", f"{tests.get('coverage', 0)}%", tests.get("quality", "unknown")),
        ("Metadata", f"{metadata.get('proper_coverage', 0)}%", metadata.get("quality", "unknown")),
        ("Formatting", "—", formatting.get("quality", "unknown")),
    ]
    
    for component, count, quality in components:
        # Color code quality
        if quality in ["good", "complete", "well_structured", "well_marked", "comprehensive"]:
            color = Colors.GREEN
        elif quality in ["moderate", "mixed", "basic", "partially_marked", "complete_unmarked"]:
            color = Colors.YELLOW
        elif quality == "none":
            color = Colors.RED
        else:
            color = Colors.DIM
        
        print(f"  {component:12} {str(count):>8} │ {color}{quality}{Colors.END}")
    
    # Overall status
    status = overall.get("status", "UNKNOWN")
    readiness = overall.get("readiness", "unknown")
    
    print(f"\n  {Colors.BOLD}Status:{Colors.END}    {status}")
    print(f"  {Colors.BOLD}Readiness:{Colors.END} {readiness}")
    
    if verbose:
        # Show recommendations
        recs = overall.get("recommendations", {})
        print(f"\n  {Colors.BOLD}Recommendations:{Colors.END}")
        for component, rec in recs.items():
            if rec == "skip":
                print(f"    • {component}: {Colors.GREEN}{rec}{Colors.END} (already complete)")
            elif rec == "generate":
                print(f"    • {component}: {Colors.YELLOW}{rec}{Colors.END} (needs creation)")
            elif rec == "inject":
                print(f"    • {component}: {Colors.YELLOW}{rec}{Colors.END} (needs injection)")
            elif rec == "format":
                print(f"    • {component}: {Colors.YELLOW}{rec}{Colors.END} (needs formatting)")
        
        # Show key issues
        all_issues = (
            problems.get('issues', [])[:3] +
            solutions.get('issues', [])[:3] +
            tests.get('issues', [])[:3] +
            formatting.get('issues', [])[:2]
        )
        
        if all_issues:
            print(f"\n  {Colors.BOLD}Key Issues:{Colors.END}")
            for issue in all_issues[:8]:  # Top 8
                print(f"    • {Colors.DIM}{issue}{Colors.END}")


def display_plan(plan: list[str], inspection: dict, dry_run: bool = False) -> None:
    """Display the execution plan in a formatted way with reasoning."""
    print_section(f"📋 EXECUTION PLAN ({len(plan)} steps)")
    
    # Show why this plan was chosen
    overall = inspection.get("overall", {})
    status = overall.get("status", "UNKNOWN")
    
    if status == "PURE_LEARNING_MATERIAL":
        print(f"  {Colors.DIM}Strategy: Full generation pipeline (no existing problems){Colors.END}")
    elif status == "NEEDS_SOLUTIONS_TESTS_METADATA":
        print(f"  {Colors.DIM}Strategy: Generate solutions, tests, and metadata{Colors.END}")
    elif status == "NEEDS_TESTS_AND_METADATA":
        print(f"  {Colors.DIM}Strategy: Generate tests and inject metadata{Colors.END}")
    elif status == "NEEDS_METADATA":
        print(f"  {Colors.DIM}Strategy: Only inject metadata (content complete){Colors.END}")
    elif status == "READY_FOR_FINALIZATION":
        solutions_quality = inspection.get("solutions", {}).get("quality", "")
        if solutions_quality == "complete_unmarked":
            print(f"  {Colors.DIM}Strategy: Format only (solutions complete but need markers){Colors.END}")
        else:
            print(f"  {Colors.DIM}Strategy: Finalization only (format and metadata){Colors.END}")
    
    print()
    
    # Group by category
    categories = {
        "Analysis": ["analyze_learning_notebook"],
        "Planning": ["assignment_plan_generation", "enhanced_test_planner"],
        "Generation": ["generate_problems", "solution_generator", "test_generator"],
        "Validation": ["solution_validator", "notebook_validator"],
        "Assembly": ["assignment_assembler"],
        "Formatting": ["format_notebook"],
        "Metadata": ["metadata_planner_injector"],
        "Output": ["create_notebook"]
    }
    
    current_category = None
    
    for i, tool in enumerate(plan, 1):
        # Determine category
        tool_category = None
        for cat, tools in categories.items():
            if tool in tools:
                tool_category = cat
                break
        
        # Print category header if changed
        if tool_category != current_category and tool_category:
            if i > 1:
                print()
            print(f"  {Colors.DIM}{tool_category}:{Colors.END}")
            current_category = tool_category
        
        # Icon based on position
        if i == 1:
            icon = "▶"
        elif i == len(plan):
            icon = "✓"
        else:
            icon = "→"
        
        print(f"    {Colors.CYAN}{icon}{Colors.END} {i:2d}. {tool}")
    
    if dry_run:
        print(f"\n{Colors.YELLOW}{Colors.BOLD}DRY RUN MODE{Colors.END} — No changes will be written\n")
    
    # Highlight key decisions
    print()
    solutions = inspection.get("solutions", {})
    
    if "solution_generator" not in plan and solutions.get("quality") == "complete_unmarked":
        print(f"  {Colors.GREEN}✓{Colors.END} {Colors.DIM}Smart decision: Skipping solution_generator (solutions exist, only need markers){Colors.END}")
    
    if "assignment_assembler" not in plan and solutions.get("count", 0) > 0:
        print(f"  {Colors.GREEN}✓{Colors.END} {Colors.DIM}Smart decision: Skipping assembly (structure already exists){Colors.END}")
    
    if "test_generator" not in plan:
        tests = inspection.get("tests", {})
        if tests.get("coverage", 0) >= 100:
            print(f"  {Colors.GREEN}✓{Colors.END} {Colors.DIM}Smart decision: Skipping test generation (100% coverage){Colors.END}")


def display_results(exec_result: dict, output_path: str) -> None:
    """Display execution results with detailed status."""
    results = exec_result.get("results", [])
    success_count = exec_result.get("success_count", 0)
    failed_count = exec_result.get("failed_count", 0)
    warning_count = exec_result.get("warning_count", 0)
    total = exec_result.get("total", 0)
    duration = exec_result.get("total_duration", 0)
    
    print_banner("✨ EXECUTION RESULTS")
    
    # Summary
    if failed_count == 0 and warning_count == 0:
        print_success(f"All {success_count}/{total} steps completed successfully!")
        print_info(f"Total time: {duration:.1f}s")
        print_info(f"Output: {Colors.BOLD}{output_path}{Colors.END}")
    elif failed_count == 0:
        print_success(f"{success_count}/{total} steps completed")
        if warning_count > 0:
            print_warning(f"{warning_count} steps completed with warnings")
        print_info(f"Total time: {duration:.1f}s")
        print_info(f"Output: {Colors.BOLD}{output_path}{Colors.END}")
    else:
        print_warning(f"Partial execution: {success_count}/{total} steps completed")
        print_error(f"{failed_count} steps failed", exit_code=0)  # Don't exit yet
        print_info(f"Total time: {duration:.1f}s")
    
    # Detailed results
    print(f"\n{Colors.BOLD}Detailed Results:{Colors.END}")
    
    for i, result in enumerate(results, 1):
        tool = result.get("tool", "unknown")
        status = result.get("status", "unknown")
        msg = result.get("result", "")
        error = result.get("error")
        warning = result.get("warning")
        step_duration = result.get("duration", 0)
        
        # Status icon and color
        if status == "success":
            icon = f"{Colors.GREEN}✓{Colors.END}"
            details = f"{msg}" if msg else "completed"
        elif status == "warning":
            icon = f"{Colors.YELLOW}⚠{Colors.END}"
            details = f"{msg}"
            if warning:
                details += f" | {Colors.DIM}Warning: {warning}{Colors.END}"
        elif status == "failed":
            icon = f"{Colors.RED}✗{Colors.END}"
            details = f"Error: {error}"
        elif status == "skipped":
            icon = f"{Colors.YELLOW}○{Colors.END}"
            details = f"Skipped: {error}"
        else:
            icon = "?"
            details = "unknown status"
        
        # Duration indicator
        dur_str = f"{Colors.DIM}({step_duration:.1f}s){Colors.END}"
        
        print(f"  {icon} {i:2d}. {tool:30} {dur_str}")
        
        # Show details if relevant
        if status in ["failed", "warning"]:
            # Truncate long messages
            if len(details) > 100:
                details = details[:97] + "..."
            print(f"      {Colors.DIM}{details}{Colors.END}")
    
    # Failed steps summary (if any)
    failed = [r for r in results if r.get("status") == "failed"]
    if failed:
        print(f"\n{Colors.RED}{Colors.BOLD}Failed Steps Summary:{Colors.END}")
        for r in failed:
            tool = r['tool']
            error = r.get('error', 'Unknown error')
            print(f"  • {tool}: {error}")
        
        # Suggest fixes
        print(f"\n{Colors.BOLD}Suggested Actions:{Colors.END}")
        
        for r in failed:
            tool = r['tool']
            error = r.get('error', '')
            
            if "'content_map'" in error:
                print(f"  • Run analyze_learning_notebook before {tool}")
            elif "'problems'" in error:
                print(f"  • Ensure problems exist or generate them before {tool}")
            elif "'solutions'" in error:
                print(f"  • Generate solutions before {tool}")
            elif "'assignment_plan'" in error:
                print(f"  • Run assignment_plan_generation before {tool}")
            elif "'notebook_data'" in error:
                print(f"  • Run assignment_assembler before {tool}")
            elif "rate_limit" in error.lower():
                print(f"  • Wait for rate limit to reset or upgrade Groq tier")
            else:
                print(f"  • Check {tool} implementation for issues")
    
    print("=" * 70)


def main() -> None:
    """Main entry point for the CLI application."""
    parser = create_parser()
    args = parser.parse_args()
    
    # Configure colors
    if args.no_color or not sys.stdout.isatty():
        Colors.disable()
    
    # Configure debug mode
    if args.debug:
        Config.DEBUG = True
    
    # Validate environment
    validate_environment()
    
    # Validate input file
    input_path = Path(args.input_notebook).resolve()
    validate_input_file(input_path)
    
    # Determine intermediate output path
    if args.output:
        output_path = Path(args.output).resolve()
    else:
        output_path = input_path.parent / f"{input_path.stem}_intermediate.ipynb"
    
    # Determine final output path
    if args.final_output:
        final_output_path = Path(args.final_output).resolve()
    else:
        final_output_path = input_path.parent / f"{input_path.stem}_nbgrader.ipynb"
    
    # Display configuration
    print_banner("🤖 INTELLIGENT NBGRADER NOTEBOOK PROCESSOR")
    print(f"{Colors.BOLD}Input:{Colors.END}          {input_path}")
    if args.output:
        print(f"{Colors.BOLD}Intermediate:{Colors.END}  {output_path}")
    print(f"{Colors.BOLD}Final Output:{Colors.END}  {final_output_path}")
    print(f"{Colors.BOLD}Mode:{Colors.END}          LLM-Only Planning (Pure AI-driven)")
    
    if args.dry_run:
        print_info("DRY RUN MODE — No changes will be written")
    if args.debug:
        print_info("DEBUG MODE — Detailed logging enabled")
    if args.verbose:
        print_info("VERBOSE MODE — Show detailed progress")
    
    print("=" * 70)
    
    # ==================== Step 1: Analysis & Planning ====================
    print_section("🔍 Step 1: Analysis & Planning")
    
    try:
        planner = PlannerAgent()
        plan_result = planner.process_notebook(
            input_path=str(input_path),
            output_path=str(final_output_path)  # Use final output path for planner
        )
    except KeyboardInterrupt:
        print_error("\n\nInterrupted by user", exit_code=130)
    except Exception as e:
        if args.debug:
            import traceback
            traceback.print_exc()
        
        # Check if it's a rate limit error
        if "rate_limit" in str(e).lower():
            print_error(
                f"Groq API rate limit exceeded.\n"
                f"Please wait a few minutes or upgrade your Groq tier.\n"
                f"Visit: https://console.groq.com/settings/billing"
            )
        else:
            print_error(f"Planning failed: {e}")
    
    if not plan_result.get("success"):
        error = plan_result.get("error", "Unknown error")
        print_error(f"Planning failed: {error}")
    
    plan = plan_result["plan"]
    context = plan_result.get("context", plan_result)
    inspection = context.get("inspection", {})
    
    # Display quality analysis
    if args.show_analysis or args.verbose:
        display_quality_analysis(inspection, verbose=True)
    else:
        display_quality_analysis(inspection, verbose=False)
    
    # Display execution plan with reasoning
    display_plan(plan, inspection, args.dry_run)
    
    # Exit if dry run
    if args.dry_run:
        print_success("\nDry run complete — stopping here")
        sys.exit(0)
    
    # ==================== Step 2: Execution ====================
    print_section("🚀 Step 2: Executing Plan")
    
    try:
        executor = Executor(context)
        exec_result = executor.execute_plan(plan)
    except KeyboardInterrupt:
        print_error("\n\nInterrupted by user during execution", exit_code=130)
    except Exception as e:
        if args.debug:
            import traceback
            traceback.print_exc()
        print_error(f"Execution failed: {e}")
    
    # ==================== Step 3: Results ====================
    display_results(exec_result, str(final_output_path))
    
    # Exit code based on results
    failed_count = exec_result.get("failed_count", 0)
    success_count = exec_result.get("success_count", 0)
    
    if failed_count > 0:
        sys.exit(1)
    elif success_count == 0:
        sys.exit(1)
    else:
        sys.exit(0)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print(f"\n\n{Colors.YELLOW}Interrupted by user{Colors.END}")
        sys.exit(130)
    except Exception as e:
        print(f"\n{Colors.RED}{Colors.BOLD}Unexpected error:{Colors.END} {e}", file=sys.stderr)
        if Config.DEBUG:
            import traceback
            traceback.print_exc()
        sys.exit(1)