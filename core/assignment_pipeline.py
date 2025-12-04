"""
Assignment Pipeline - Complete workflow with test generation
Analyzer → Test Generator → Re-Analyzer → Metadata Planner → Injector → Validator

UPDATED: Test strategies optional (can be None or provided from learning pipeline)
"""

from typing import Dict, Any, Optional
from pathlib import Path
import time

from agents.analyzer_agent import AnalyzerAgent
from agents.test_generator_agent import TestGeneratorAgent
from agents.formatter_agent import FormatterAgent
from agents.metadata_planner import MetadataPlanner
from agents.validator_agent import ValidatorAgent
from core.notebook_parser import NotebookParser
from core.metadata_injector import MetadataInjector
from core.notebook_writer import NotebookWriter
from config import Config


class AssignmentPipeline:
    """
    Complete assignment generation pipeline with optional test strategies
    
    Pipeline Flow:
    1. Parse notebook
    2. Analyze ORIGINAL cells (understand structure)
    3. Generate test cells (with optional strategies from learning pipeline)
    4. RE-ANALYZE COMPLETE notebook (fresh analysis of ALL cells)
    5. Plan metadata for ALL cells (using complete analysis)
    6. Inject metadata into ALL cells
    7. Validate final result
    8. Write output
    
    Key Features:
    - Optional test strategies (from learning pipeline or None)
    - Complete re-analysis after test generation
    - Uses Groq for analysis and test generation
    """
    
    def __init__(self, validate: bool = True):
        """Initialize all pipeline components"""
        print("🎯 Initializing Assignment Pipeline...")
        
        Config.validate()
        
        self.parser = NotebookParser()
        self.analyzer = AnalyzerAgent()
        self.formatter = FormatterAgent()
        self.test_generator = TestGeneratorAgent()
        self.metadata_planner = MetadataPlanner()
        self.metadata_injector = MetadataInjector()
        self.validator = ValidatorAgent()
        self.writer = NotebookWriter()
        
        self.validate = validate
        
        print("✅ Pipeline initialized")
        print("   → Analyzer: Ready")
        print("   → Test Generator: Ready")
        print("   → Metadata Planner: Ready")
        print("   → Validator: Ready")
        print()
    
    def process_notebook(
        self, 
        input_path: str, 
        output_path: Optional[str] = None,
        test_strategy: Optional[list] = None
    ) -> Dict[str, Any]:
        """
        Process notebook through complete pipeline
        
        Args:
            input_path: Path to input notebook
            output_path: Path to output notebook (optional)
            test_strategy: Optional test strategies from learning pipeline (default: None)
            
        Returns:
            Processing results dictionary
        """
        start_time = time.time()
        
        print("=" * 70)
        print("🚀 ASSIGNMENT GENERATION PIPELINE")
        print("=" * 70)
        print()
        
        if test_strategy:
            print(f"   📊 Test strategies provided: {len(test_strategy)} strategies")
        else:
            print(f"   📊 Test strategies: None (direct generation)")
        print()
        
        # Generate output path if not provided
        if output_path is None:
            input_path_obj = Path(input_path)
            output_path = str(input_path_obj.parent / f"{input_path_obj.stem}_complete.ipynb")
        
        try:
            # ================================================================
            # STEP 1: Parse notebook
            # ================================================================
            print("📄 Step 1/9: Parsing notebook")
            print(f"   Input: {input_path}")
            
            notebook_data = self.parser.parse(input_path)
            initial_summary = self.parser.get_cell_summary(notebook_data)
            
            print(f"   ✓ Parsed successfully")
            print(f"   ✓ Total cells: {initial_summary['total_cells']}")
            print(f"      - Code: {initial_summary['code_cells']}")
            print(f"      - Markdown: {initial_summary['markdown_cells']}")
            
            # ================================================================
            # STEP 2: Analyze ORIGINAL cells
            # ================================================================
            print("\n🔍 Step 2/9: Analyzing original cells")
            print("   → Understanding cell purposes and structure...")
            
            initial_analysis = self.analyzer.analyze_notebook(notebook_data)
            
            print(f"   ✓ Analyzed {len(initial_analysis)} cells")
            
            cell_type_counts = self._count_cell_purposes(initial_analysis)
            print(f"   ✓ Cell breakdown:")
            for purpose, count in sorted(cell_type_counts.items()):
                print(f"      - {purpose}: {count}")
            
            solution_count = cell_type_counts.get("solution", 0)
            
            if solution_count == 0:
                print(f"   ⚠️  Warning: No solution cells found")
            
            # ================================================================
            # STEP 3: Generate test cells
            # ================================================================
            print("\n🧪 Step 3/9: Generating test cells")
            
            if test_strategy:
                print(f"   → Using {len(test_strategy)} provided test strategies")
            else:
                print("   → Using direct test generation (no strategies)")
            
            notebook_with_tests, test_metadata = self.test_generator.generate_tests(
                notebook_data, 
                initial_analysis,
                test_strategy=test_strategy
            )
            
            cells_added = len(notebook_with_tests["cells"]) - initial_summary["total_cells"]
            
            print(f"   ✓ Test generation complete")
            print(f"   ✓ Added {cells_added} test cells")
            
            if cells_added == 0:
                print(f"   ⚠️  Warning: No test cells were generated")

            # ================================================================
            # STEP 4: Format cells
            # ================================================================
            print("\n🎨 Step 4/9: Formatting cells")
            print("   → Adding solution markers...")
            print("   → Adding placeholders...")
            print("   → Adding test markers...")
            print("   → Cleaning code...")
            
            # First, create preliminary metadata plan for formatting
            preliminary_analysis = self.analyzer.analyze_notebook(notebook_with_tests)
            preliminary_metadata = self.metadata_planner.plan_metadata(
                notebook_with_tests,
                preliminary_analysis
            )
            
            # Format cells
            formatted_notebook, formatting_report = self.formatter.format_notebook(
                notebook_with_tests,
                preliminary_metadata
            )

            print(f"   ✓ Formatting complete")
            print(f"   ✓ Solution markers: {formatting_report['statistics']['solution_markers_added']}")
            print(f"   ✓ Placeholders: {formatting_report['statistics']['placeholders_added']}")
            print(f"   ✓ Test markers: {formatting_report['statistics']['test_markers_added']}")
        
        
            # ================================================================
            # STEP 5: RE-ANALYZE COMPLETE NOTEBOOK
            # ================================================================
            print("\n🔍 Step 5/9: Re-analyzing COMPLETE notebook")
            print("   → Running FULL analysis on notebook with test cells...")
            
            complete_analysis = self.analyzer.analyze_notebook(formatted_notebook)
            
            complete_cell_count = len(formatted_notebook["cells"])
            analysis_count = len(complete_analysis)
            
            print(f"   ✓ Complete analysis finished")
            print(f"   ✓ Analyzed {analysis_count} cells")
            
            if analysis_count != complete_cell_count:
                print(f"   ⚠️  Warning: Analysis count mismatch")
            
            complete_cell_counts = self._count_cell_purposes(complete_analysis)
            print(f"   ✓ Final cell breakdown:")
            for purpose, count in sorted(complete_cell_counts.items()):
                print(f"      - {purpose}: {count}")
            
            # ================================================================
            # STEP 6: Plan metadata for ALL cells
            # ================================================================
            print("\n📋 Step 6/9: Planning metadata for all cells")
            print("   → Using complete analysis...")
            
            metadata_plan = self.metadata_planner.plan_metadata(
                formatted_notebook, 
                complete_analysis
            )
            
            print(f"   ✓ Metadata plan created")
            print(f"   ✓ Planned metadata for {len(metadata_plan)} cells")
            
            grading_stats = self._calculate_grading_stats(metadata_plan)
            
            print(f"   ✓ Grading summary:")
            print(f"      - Total points: {grading_stats['total_points']}")
            print(f"      - Graded cells: {grading_stats['graded_cells']}")
            print(f"      - Test cells: {grading_stats['test_cells']}")
            
            # ================================================================
            # STEP 7: Inject metadata
            # ================================================================
            print("\n💉 Step 7/9: Injecting metadata")
            
            final_notebook = self.metadata_injector.inject_metadata(
                formatted_notebook, 
                metadata_plan
            )
            
            print(f"   ✓ Metadata injected")
            print(f"   ✓ NBGrader schema: {Config.NBGRADER_VERSION}")
            
            # ================================================================
            # STEP 8: Validate
            # ================================================================
            validation_report = None
            
            if self.validate:
                print("\n✅ Step 8/9: Validating notebook")
                
                validation_report = self.validator.validate_notebook(final_notebook)
                
                is_valid = validation_report.get("is_valid", False)
                issues = validation_report.get("issues", [])
                
                print(f"   ✓ Validation complete")
                print(f"   ✓ Status: {'PASS ✓' if is_valid else 'FAIL ✗'}")
                print(f"   ✓ Issues: {len(issues)}")
                
                errors = [i for i in issues if i.get("severity") == "error"]
                warnings = [i for i in issues if i.get("severity") == "warning"]
                
                if errors:
                    print(f"   ⚠️  Errors ({len(errors)}):")
                    for error in errors[:3]:
                        print(f"      - Cell {error.get('cell_index')}: {error.get('message')}")
            else:
                print("\n⏭️  Step 8/9: Validation skipped")
            
            # ================================================================
            # STEP 9: Write output files
            # ================================================================
            print("\n💾 Step 9/9: Writing output files...")
            
            output_file = self.writer.write(final_notebook, output_path, backup=True)
            print(f"   ✓ Notebook saved: {output_file}")
            
            report_path = self._write_report(
                input_path, output_file, 
                initial_summary, final_notebook,
                initial_analysis, complete_analysis,
                metadata_plan, validation_report,
                cells_added, test_strategy
            )
            print(f"   ✓ Report saved: {report_path}")
            
            # ================================================================
            # Final summary
            # ================================================================
            elapsed_time = time.time() - start_time
            final_summary = self.parser.get_cell_summary(final_notebook)
            
            print("\n" + "=" * 70)
            print("✅ PIPELINE COMPLETE")
            print("=" * 70)
            print(f"   Input:  {initial_summary['total_cells']} cells")
            print(f"   Output: {final_summary['total_cells']} cells (+{cells_added})")
            print(f"   Tests:  {cells_added} test cells")
            print(f"   Points: {grading_stats['total_points']} total")
            
            if validation_report:
                is_valid = validation_report.get('is_valid', False)
                print(f"   Valid:  {'Yes ✓' if is_valid else 'No ✗'}")
            
            print(f"   Time:   {elapsed_time:.1f}s")
            print()
            print(f"📁 Output: {output_file}")
            print(f"📊 Report: {report_path}")
            print("=" * 70)
            print()
            
            return {
                "success": True,
                "input_path": input_path,
                "output_path": output_file,
                "report_path": report_path,
                "cells_original": initial_summary['total_cells'],
                "cells_final": final_summary['total_cells'],
                "cells_added": cells_added,
                "total_points": grading_stats['total_points'],
                "validation": validation_report,
                "elapsed_time": elapsed_time
            }
            
        except Exception as e:
            elapsed_time = time.time() - start_time
            
            print(f"\n❌ PIPELINE FAILED")
            print("=" * 70)
            print(f"Error: {e}")
            print(f"Time: {elapsed_time:.1f}s")
            print("=" * 70)
            print()
            
            import traceback
            traceback.print_exc()
            
            return {
                "success": False,
                "input_path": input_path,
                "error": str(e),
                "elapsed_time": elapsed_time
            }
    
    # ========================================================================
    # HELPER METHODS
    # ========================================================================
    
    def _count_cell_purposes(self, analysis: list) -> Dict[str, int]:
        """Count cells by purpose"""
        counts = {}
        for item in analysis:
            purpose = item.get("purpose", "unknown")
            counts[purpose] = counts.get(purpose, 0) + 1
        return counts
    
    def _calculate_grading_stats(self, metadata_plan: list) -> Dict[str, int]:
        """Calculate grading statistics"""
        stats = {
            "total_points": 0,
            "graded_cells": 0,
            "solution_cells": 0,
            "test_cells": 0,
            "student_answer_cells": 0
        }
        
        for item in metadata_plan:
            purpose = item.get("purpose", "")
            grade_type = item.get("grade_type", "none")
            points = item.get("points", 0)
            
            if grade_type in ["autograded", "manual"]:
                stats["graded_cells"] += 1
                stats["total_points"] += points
            
            if purpose == "solution":
                stats["solution_cells"] += 1
            elif purpose == "tests":
                stats["test_cells"] += 1
            elif purpose == "student_answer":
                stats["student_answer_cells"] += 1
        
        return stats
    
    def _write_report(
        self,
        input_path: str,
        output_path: str,
        initial_summary: Dict[str, Any],
        final_notebook: Dict[str, Any],
        initial_analysis: list,
        complete_analysis: list,
        metadata_plan: list,
        validation_report: Optional[Dict],
        cells_added: int,
        test_strategy: Optional[list]
    ) -> str:
        """Write pipeline report"""
        report_dir = Path(output_path).parent / "reports"
        report_dir.mkdir(exist_ok=True)
        
        report_path = report_dir / f"{Path(output_path).stem}_pipeline_report.txt"
        
        lines = [
            "=" * 70,
            "ASSIGNMENT GENERATION PIPELINE REPORT",
            "=" * 70,
            "",
            "PIPELINE STAGES (8 steps):",
            "  1. Parse notebook",
            "  2. Analyze original cells",
            "  3. Generate tests",
        ]
        
        if test_strategy:
            lines.append(f"     - Using {len(test_strategy)} provided test strategies")
        else:
            lines.append("     - Direct test generation (no strategies)")
        
        lines.extend([
            "  4. Re-analyze complete notebook",
            "  5. Plan metadata",
            "  6. Inject metadata",
            "  7. Validate",
            "  8. Write output",
            "",
            "FILES:",
            f"  Input:  {input_path}",
            f"  Output: {output_path}",
            "",
            "CELL STATISTICS:",
            f"  Original: {initial_summary['total_cells']} cells",
            f"  Final: {len(final_notebook.get('cells', []))} cells",
            f"  Added: {cells_added} test cells",
            "",
        ])
        
        # Add grading stats
        grading_stats = self._calculate_grading_stats(metadata_plan)
        lines.extend([
            "GRADING:",
            f"  Total points: {grading_stats['total_points']}",
            f"  Graded cells: {grading_stats['graded_cells']}",
            f"  Test cells: {grading_stats['test_cells']}",
            "",
        ])
        
        # Add validation if available
        if validation_report:
            is_valid = validation_report.get("is_valid", False)
            issues = validation_report.get("issues", [])
            lines.extend([
                "VALIDATION:",
                f"  Status: {'VALID' if is_valid else 'INVALID'}",
                f"  Issues: {len(issues)}",
                "",
            ])
        
        lines.extend([
            "=" * 70,
        ])
        
        with open(report_path, 'w', encoding='utf-8') as f:
            f.write("\n".join(lines))
        
        return str(report_path)