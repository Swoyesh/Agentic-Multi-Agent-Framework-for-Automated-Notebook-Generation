"""
Learning Notebook Pipeline - Main Entry Point
Runs the complete pipeline from learning notebook to instructor assignment.

Pipeline Steps:
1. LearningAnalyzerAgent - Analyze learning content
2. AssignmentPlannerAgent - Plan assignment structure
3. ProblemGeneratorAgent - Generate problem statements
4. SolutionGeneratorAgent - Generate reference solutions
5. SolutionValidatorAgent - Validate solutions work
6. EnhancedTestPlannerAgent - Plan test strategies
7. AssignmentAssemblerAgent - Assemble into notebook

Usage:
    python learning_main.py <learning_notebook.ipynb> [--output output.ipynb] [--skip-validation]
"""

import sys
import os
import argparse
import json
from pathlib import Path
from datetime import datetime
from typing import Optional

# Import all agents
from agents.learning_analyzer_agent import LearningAnalyzerAgent
from agents.assignment_planner_agent import AssignmentPlannerAgent
from agents.problem_generator_agent import ProblemGeneratorAgent
from agents.solution_generator_agent import SolutionGeneratorAgent
from agents.solution_validator_agent import SolutionValidatorAgent
from agents.enhanced_test_planner_agent import EnhancedTestPlannerAgent
from agents.assignment_assembler_agent import AssignmentAssemblerAgent

from config import Config


class LearningPipeline:
    """
    Complete pipeline for converting learning notebooks to assignments
    """
    
    def __init__(self, debug: bool = True):
        """
        Initialize the pipeline
        
        Args:
            debug: Enable debug logging
        """
        self.debug = debug
        Config.DEBUG = debug
        
        self._log("\n" + "=" * 70)
        self._log("🚀 LEARNING NOTEBOOK PIPELINE")
        self._log("=" * 70)
    
    def run(
        self,
        input_notebook: str,
        output_notebook: Optional[str] = None,
        skip_validation: bool = False,
        output_dir: Optional[str] = None
    ) -> dict:
        """
        Run the complete pipeline
        
        Args:
            input_notebook: Path to learning notebook (.ipynb)
            output_notebook: Path for output notebook (optional)
            skip_validation: Skip solution validation step
            output_dir: Directory for intermediate files (optional)
            
        Returns:
            Dictionary with pipeline results and paths
        """
        # Setup paths
        input_path = Path(input_notebook)
        if not input_path.exists():
            raise FileNotFoundError(f"Input notebook not found: {input_notebook}")
        
        # Create output directory
        if output_dir:
            out_dir = Path(output_dir)
        else:
            out_dir = input_path.parent / "output"
        
        out_dir.mkdir(parents=True, exist_ok=True)
        
        # Generate output paths
        base_name = input_path.stem
        paths = {
            "content_map": out_dir / f"{base_name}_content_map.json",
            "assignment_plan": out_dir / f"{base_name}_assignment_plan.json",
            "problems": out_dir / f"{base_name}_problems.json",
            "solutions": out_dir / f"{base_name}_solutions.json",
            "validation_report": out_dir / f"{base_name}_validation_report.json",
            "test_strategies": out_dir / f"{base_name}_test_strategies.json",
            "output_notebook": output_notebook or out_dir / f"{base_name}_assignment.ipynb",
            "assembly_report": out_dir / f"{base_name}_assembly_report.json",
            "pipeline_report": out_dir / f"{base_name}_pipeline_report.json"
        }
        
        # Initialize results
        results = {
            "input_notebook": str(input_path),
            "output_notebook": str(paths["output_notebook"]),
            "timestamp_start": datetime.now().isoformat(),
            "steps": {},
            "success": False
        }
        
        try:
            # STEP 1: Analyze Learning Content
            self._log("\n" + "=" * 70)
            self._log("STEP 1/7: ANALYZING LEARNING CONTENT")
            self._log("=" * 70)
            
            analyzer = LearningAnalyzerAgent()
            content_map = analyzer.analyze(str(input_path))
            analyzer.save_content_map(content_map, str(paths["content_map"]))
            
            results["steps"]["1_analyze"] = {
                "status": "success",
                "output": str(paths["content_map"]),
                "topics": len(content_map.get("topics", [])),
                "concepts": len(content_map.get("concepts", []))
            }
            
            self._log(f"\n✅ Step 1 complete: {len(content_map['topics'])} topics identified")
            
            # STEP 2: Plan Assignment
            self._log("\n" + "=" * 70)
            self._log("STEP 2/7: PLANNING ASSIGNMENT")
            self._log("=" * 70)
            
            planner = AssignmentPlannerAgent()
            assignment_plan = planner.plan_assignment(content_map)
            planner.save_assignment_plan(assignment_plan, str(paths["assignment_plan"]))
            
            num_problems = len(assignment_plan.get("problems", []))
            total_points = assignment_plan["assignment_metadata"].get("total_points", 0)
            
            results["steps"]["2_plan"] = {
                "status": "success",
                "output": str(paths["assignment_plan"]),
                "problems": num_problems,
                "total_points": total_points
            }
            
            self._log(f"\n✅ Step 2 complete: {num_problems} problems planned ({total_points} points)")
            
            # STEP 3: Generate Problems
            self._log("\n" + "=" * 70)
            self._log("STEP 3/7: GENERATING PROBLEM STATEMENTS")
            self._log("=" * 70)
            
            problem_gen = ProblemGeneratorAgent()
            problems = problem_gen.generate_all_problems(assignment_plan, content_map)
            problem_gen.save_problems(problems, str(paths["problems"]))
            
            results["steps"]["3_problems"] = {
                "status": "success",
                "output": str(paths["problems"]),
                "problems_generated": len(problems)
            }
            
            self._log(f"\n✅ Step 3 complete: {len(problems)} problem statements generated")
            
            # STEP 4: Generate Solutions
            self._log("\n" + "=" * 70)
            self._log("STEP 4/7: GENERATING REFERENCE SOLUTIONS")
            self._log("=" * 70)
            
            solution_gen = SolutionGeneratorAgent()
            solutions = solution_gen.generate_all_solutions(problems, assignment_plan)
            solution_gen.save_solutions(solutions, str(paths["solutions"]))
            
            results["steps"]["4_solutions"] = {
                "status": "success",
                "output": str(paths["solutions"]),
                "solutions_generated": len(solutions)
            }
            
            self._log(f"\n✅ Step 4 complete: {len(solutions)} solutions generated")
            
            # STEP 5: Validate Solutions (optional)
            if not skip_validation:
                self._log("\n" + "=" * 70)
                self._log("STEP 5/7: VALIDATING SOLUTIONS")
                self._log("=" * 70)
                
                validator = SolutionValidatorAgent()
                validation_report = validator.validate_all_solutions(solutions, problems)
                validator.save_validation_report(validation_report, str(paths["validation_report"]))
                
                valid_count = validation_report.get("valid_solutions", 0)
                total_solutions = validation_report.get("total_solutions", 0)
                
                results["steps"]["5_validation"] = {
                    "status": "success",
                    "output": str(paths["validation_report"]),
                    "valid_solutions": valid_count,
                    "total_solutions": total_solutions,
                    "validation_rate": validation_report.get("validation_rate", 0.0)
                }
                
                self._log(f"\n✅ Step 5 complete: {valid_count}/{total_solutions} solutions valid")
                
                # Warning if validation rate is low
                if validation_report.get("validation_rate", 0) < 0.5:
                    self._log("\n⚠️  WARNING: Less than 50% of solutions passed validation!")
                    self._log("   Consider reviewing the solutions before continuing.")
            else:
                self._log("\n⏭️  Step 5 skipped: Solution validation disabled")
                results["steps"]["5_validation"] = {"status": "skipped"}
            
            # STEP 6: Plan Tests
            self._log("\n" + "=" * 70)
            self._log("STEP 6/7: PLANNING TEST STRATEGIES")
            self._log("=" * 70)
            
            test_planner = EnhancedTestPlannerAgent()
            test_strategies = test_planner.plan_all_tests(
                problems, assignment_plan, solutions, content_map
            )
            test_planner.save_test_strategies(test_strategies, str(paths["test_strategies"]))
            
            results["steps"]["6_test_planning"] = {
                "status": "success",
                "output": str(paths["test_strategies"]),
                "strategies_created": len(test_strategies)
            }
            
            self._log(f"\n✅ Step 6 complete: {len(test_strategies)} test strategies created")
            
            # STEP 7: Assemble Notebook
            self._log("\n" + "=" * 70)
            self._log("STEP 7/7: ASSEMBLING ASSIGNMENT NOTEBOOK")
            self._log("=" * 70)
            
            assembler = AssignmentAssemblerAgent(use_llm_for_intro=False)
            assembly_report = assembler.assemble(
                assignment_plan=assignment_plan,
                problems=problems,
                solutions=solutions,
                content_map=content_map,
                output_path=str(paths["output_notebook"])
            )
            assembler.save_assembly_report(assembly_report, str(paths["assembly_report"]))
            
            results["steps"]["7_assembly"] = {
                "status": "success",
                "output": str(paths["output_notebook"]),
                "total_cells": assembly_report.get("total_cells", 0),
                "problems": assembly_report.get("total_problems", 0)
            }
            
            self._log(f"\n✅ Step 7 complete: Notebook assembled ({assembly_report['total_cells']} cells)")
            
            # Mark success
            results["success"] = True
            results["timestamp_end"] = datetime.now().isoformat()
            
            # Save pipeline report
            with open(paths["pipeline_report"], 'w') as f:
                json.dump(results, f, indent=2)
            
            # Print summary
            self._print_summary(results)
            
            return results
            
        except Exception as e:
            self._log(f"\n❌ PIPELINE FAILED: {e}")
            
            results["success"] = False
            results["error"] = str(e)
            results["timestamp_end"] = datetime.now().isoformat()
            
            # Save failed report
            with open(paths["pipeline_report"], 'w') as f:
                json.dump(results, f, indent=2)
            
            raise
    
    def _print_summary(self, results: dict):
        """Print pipeline execution summary"""
        
        self._log("\n" + "=" * 70)
        self._log("🎉 PIPELINE COMPLETE!")
        self._log("=" * 70)
        
        self._log(f"\n📊 SUMMARY:")
        self._log(f"   Input: {results['input_notebook']}")
        self._log(f"   Output: {results['output_notebook']}")
        
        for step_name, step_data in results["steps"].items():
            if step_data.get("status") == "success":
                self._log(f"\n✅ {step_name.replace('_', ' ').title()}:")
                for key, value in step_data.items():
                    if key not in ["status", "output"]:
                        self._log(f"      {key}: {value}")
        
        self._log("\n📁 OUTPUT FILES:")
        for step_data in results["steps"].values():
            if "output" in step_data:
                self._log(f"   • {step_data['output']}")
        
        self._log("\n🚀 NEXT STEPS:")
        self._log("   1. Review the generated assignment notebook")
        self._log("   2. Run it through the existing pipeline (main.py) to:")
        self._log("      - Generate test cases")
        self._log("      - Add nbgrader metadata")
        self._log("      - Create student version")
        self._log(f"\n   Command: python main.py {results['output_notebook']}")
        
        self._log("\n" + "=" * 70)
    
    def _log(self, msg: str):
        """Log message if debug enabled"""
        if self.debug:
            print(msg)


# ============================================================================
# COMMAND LINE INTERFACE
# ============================================================================

def main():
    parser = argparse.ArgumentParser(
        description="Learning Notebook Pipeline - Convert learning notebooks to assignments",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Basic usage
  python learning_main.py examples/learning.ipynb
  
  # Custom output path
  python learning_main.py examples/learning.ipynb --output my_assignment.ipynb
  
  # Skip validation (faster)
  python learning_main.py examples/learning.ipynb --skip-validation
  
  # Custom output directory
  python learning_main.py examples/learning.ipynb --output-dir ./my_output
  
  # Quiet mode (no debug output)
  python learning_main.py examples/learning.ipynb --quiet
        """
    )
    
    parser.add_argument(
        "input_notebook",
        help="Path to learning notebook (.ipynb)"
    )
    
    parser.add_argument(
        "-o", "--output",
        help="Path for output assignment notebook (default: input_dir/output/input_assignment.ipynb)"
    )
    
    parser.add_argument(
        "--output-dir",
        help="Directory for intermediate files (default: input_dir/output)"
    )
    
    parser.add_argument(
        "--skip-validation",
        action="store_true",
        help="Skip solution validation step (faster but less safe)"
    )
    
    parser.add_argument(
        "-q", "--quiet",
        action="store_true",
        help="Quiet mode - disable debug output"
    )
    
    args = parser.parse_args()
    
    # Validate config
    try:
        Config.validate()
    except ValueError as e:
        print(f"❌ Configuration error: {e}")
        print("\nPlease ensure GROQ_API_KEY is set in your .env file or environment.")
        sys.exit(1)
    
    # Run pipeline
    try:
        pipeline = LearningPipeline(debug=not args.quiet)
        
        results = pipeline.run(
            input_notebook=args.input_notebook,
            output_notebook=args.output,
            skip_validation=args.skip_validation,
            output_dir=args.output_dir
        )
        
        if results["success"]:
            print(f"\n✅ Success! Assignment notebook created: {results['output_notebook']}")
            sys.exit(0)
        else:
            print(f"\n❌ Pipeline failed. Check the logs above for details.")
            sys.exit(1)
            
    except FileNotFoundError as e:
        print(f"\n❌ Error: {e}")
        sys.exit(1)
    except KeyboardInterrupt:
        print("\n\n⚠️  Pipeline interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()