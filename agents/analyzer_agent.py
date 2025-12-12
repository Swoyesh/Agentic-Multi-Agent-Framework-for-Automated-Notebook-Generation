"""
Analyzer Agent - LLM-based notebook analysis with comprehensive quality metrics
Provides both per-cell analysis and aggregate quality assessment for planning
"""
import json
from typing import Dict, List, Any, Optional
from groq import Groq
from config import Config
from utils.prompts import ANALYZER_SYSTEM_PROMPT, ANALYZER_USER_PROMPT


class AnalyzerAgent:
    """
    LLM-based agent to analyze notebook cells using Groq API.
    Provides comprehensive quality analysis for intelligent planning.
    """
    
    def __init__(self):
        """Initialize the analyzer agent with Groq client."""
        Config.validate()
        self.client = Groq(api_key=Config.GROQ_API_KEY)
        self.model = Config.GROQ_MODEL_NAME
        self.max_tokens = Config.MAX_TOKENS
        self.temperature = Config.TEMPERATURE
    
    def analyze_notebook(self, notebook_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Comprehensive notebook analysis including:
        - Per-cell structural analysis
        - Aggregate quality metrics for planning
        
        Args:
            notebook_data: Parsed notebook dictionary
            
        Returns:
            Dictionary with:
            - "cells": List of per-cell analyses
            - "quality_analysis": Comprehensive quality metrics
        """
        
        print("🔍 Analyzing notebook with LLM (Groq)...")
        
        # Step 1: Per-cell LLM analysis
        cell_analysis = self._analyze_cells_with_llm(notebook_data)
        
        # Step 2: Compute quality metrics from analysis
        quality_analysis = self._compute_quality_metrics(cell_analysis, notebook_data)
        
        print(f"✅ Analysis complete: {len(cell_analysis)} cells analyzed")
        print(f"📊 Quality metrics computed")
        
        return {
            "cells": cell_analysis,
            "quality_analysis": quality_analysis
        }
    
    def _analyze_cells_with_llm(self, notebook_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        LLM-based cell analysis with robust error handling and fallback.
        
        Args:
            notebook_data: Parsed notebook
            
        Returns:
            List of cell analyses
        """
        
        # Prepare content for LLM
        notebook_content = self._prepare_notebook_content(notebook_data)
        cells_count = len(notebook_data.get('cells', []))

        # Create prompt
        user_prompt = ANALYZER_USER_PROMPT.format(
            notebook_content=notebook_content
        )

        try:
            # Calculate appropriate max_tokens based on notebook size
            # Estimate: ~200 tokens per cell analysis + 1000 for structure
            estimated_tokens = cells_count * 200 + 1000
            max_tokens = max(self.max_tokens, min(estimated_tokens, 8000))  # Cap at 8000
            
            if Config.DEBUG:
                print(f"📝 Requesting LLM analysis for {cells_count} cells (max_tokens: {max_tokens})")
            
            response = self.client.chat.completions.create(
                model=self.model,
                max_tokens=max_tokens,
                temperature=self.temperature,
                messages=[
                    {"role": "system", "content": ANALYZER_SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt}
                ]
            )

            response_text = response.choices[0].message.content
            
            if Config.DEBUG:
                print(f"📝 LLM response received (length: {len(response_text)} chars)")

            # Parse and validate response
            analysis_results = self._parse_llm_response(response_text)
            
            # Validate we got analysis for all cells
            if len(analysis_results) < cells_count:
                print(f"⚠ Warning: Only {len(analysis_results)}/{cells_count} cells analyzed")
            
            return analysis_results

        except json.JSONDecodeError as e:
            print(f"❌ JSON Parse Error: {e}")
            print(f"⚠️ Response may have been truncated. Attempting recovery...")
            
            # Try to recover partial JSON
            try:
                analysis_results = self._parse_partial_json(response_text, notebook_data)
                print(f"✅ Recovered {len(analysis_results)} cell analyses")
                return analysis_results
            except Exception as fallback_error:
                print(f"❌ Recovery failed: {fallback_error}")
                print(f"⚠️ Falling back to heuristic analysis")
                return self._create_basic_analysis(notebook_data)
        
        except Exception as e:
            print(f"❌ Groq API Error: {e}")
            print(f"⚠️ Falling back to heuristic analysis")
            return self._create_basic_analysis(notebook_data)
    
    def _compute_quality_metrics(
        self, 
        cell_analysis: List[Dict[str, Any]], 
        notebook_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Compute comprehensive quality metrics from cell analysis.
        This provides the intelligence for planning decisions.
        
        Args:
            cell_analysis: Per-cell analysis results
            notebook_data: Original notebook data
            
        Returns:
            Quality metrics dictionary
        """
        
        cells = notebook_data.get('cells', [])
        
        # Analyze each component
        problems_quality = self._analyze_problems_quality(cell_analysis, cells)
        solutions_quality = self._analyze_solutions_quality(cell_analysis, cells)
        tests_quality = self._analyze_tests_quality(cell_analysis, cells)
        metadata_quality = self._analyze_metadata_quality(cells)
        formatting_quality = self._analyze_formatting_quality(cells, cell_analysis)
        
        # Overall assessment
        overall = self._assess_overall_quality(
            problems_quality,
            solutions_quality,
            tests_quality,
            metadata_quality,
            formatting_quality
        )

        return {
            "problems": problems_quality,
            "solutions": solutions_quality,
            "tests": tests_quality,
            "metadata": metadata_quality,
            "formatting": formatting_quality,
            "overall": overall
        }
    
    def _analyze_problems_quality(
        self, 
        cell_analysis: List[Dict[str, Any]], 
        cells: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Analyze problem statement quality and completeness."""
        
        # Find cells identified as descriptions/problems
        problem_cells = [
            (i, analysis) for i, analysis in enumerate(cell_analysis)
            if analysis.get('purpose') in ['description', 'readonly'] and
            cells[analysis.get('cell_index', i)].get('cell_type') == 'markdown'
        ]
        
        # Problem quality indicators
        strong_indicators = ['### BEGIN PROBLEM', '## Problem', '### Problem', '#### Problem']
        weak_indicators = ['exercise', 'question', 'task', 'implement', 'write', 'create']
        
        strong_problems = []
        weak_problems = []
        
        for idx, analysis in problem_cells:
            cell_idx = analysis.get('cell_index', idx)
            if cell_idx >= len(cells):
                continue
                
            cell = cells[cell_idx]
            source = ''.join(cell.get('source', [])).lower()
            
            if any(indicator.lower() in source for indicator in strong_indicators):
                strong_problems.append(cell_idx)
            elif any(indicator in source for indicator in weak_indicators):
                weak_problems.append(cell_idx)
        
        count = len(strong_problems) + len(weak_problems)
        
        # Quality assessment
        if count == 0:
            quality = "none"
            issues = ["No problems detected in notebook"]
            recommendation = "generate"
        elif len(strong_problems) == count:
            quality = "well_structured"
            issues = []
            recommendation = "skip"
        elif len(strong_problems) > 0:
            quality = "mixed"
            issues = [f"{len(weak_problems)} problems lack clear structure markers"]
            recommendation = "assess"
        else:
            quality = "poorly_structured"
            issues = ["Problems detected but lack proper BEGIN PROBLEM markers"]
            recommendation = "assess"
        
        # Check completeness (substantial content)
        complete_count = sum(
            1 for idx in strong_problems + weak_problems
            if idx < len(cells) and len(''.join(cells[idx].get('source', []))) > 50
        )
        
        completeness = "complete" if complete_count == count and count > 0 else "incomplete"
        
        return {
            "count": count,
            "strong_markers": len(strong_problems),
            "weak_markers": len(weak_problems),
            "quality": quality,
            "completeness": completeness,
            "issues": issues,
            "recommendation": recommendation
        }
    
    def _analyze_solutions_quality(
        self, 
        cell_analysis: List[Dict[str, Any]], 
        cells: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Analyze solution quality, completeness, and markers."""
        
        # Find cells identified as solutions
        solution_cells = [
        (i, analysis) for i, analysis in enumerate(cell_analysis)
        if analysis.get('purpose') == 'solution'
        ]
        
        strong_solutions = []
        weak_solutions = []
        placeholder_solutions = []
        
        for idx, analysis in solution_cells:
            cell_idx = analysis.get('cell_index', idx)
            if cell_idx >= len(cells):
                continue
                
            cell = cells[cell_idx]
            source = ''.join(cell.get('source', []))
            source_upper = source.upper()
            
            # Check for strong markers
            has_strong_marker = '### BEGIN SOLUTION' in source or '# SOLUTION' in source
            
            # Check if it's a placeholder - be more aggressive
            is_placeholder = False
            
            # Very short code (less than 20 chars meaningful code)
            code_only = source.replace('#', '').replace('BEGIN SOLUTION', '').replace('END SOLUTION', '').strip()
            if len(code_only) < 20:
                is_placeholder = True
            # Contains ONLY placeholder keywords
            elif any(word in source_upper for word in ['PASS', '...', 'YOUR CODE', 'TODO', 'FIXME', 'NOTIMPLEMENTED', 'RAISE NOTIMPLEMENTEDERROR']):
                # Check if there's any real logic
                code_lines = [
                    line.strip() for line in source.split('\n') 
                    if line.strip() 
                    and not line.strip().startswith('#')
                    and 'BEGIN SOLUTION' not in line
                    and 'END SOLUTION' not in line
                ]
                # If only 1-2 lines and they're placeholders
                meaningful_lines = [l for l in code_lines if l not in ['pass', '...', '']]
                if len(meaningful_lines) <= 1:
                    is_placeholder = True
            
            if is_placeholder:
                placeholder_solutions.append(cell_idx)
            elif has_strong_marker:
                strong_solutions.append(cell_idx)
            else:
                weak_solutions.append(cell_idx)
        
        count = len(solution_cells)
        real_solutions = len(strong_solutions) + len(weak_solutions)
        
        # Expected count from problems
        problem_cells = [
            a for a in cell_analysis 
            if a.get('purpose') in ['description', 'readonly'] 
            and cells[a.get('cell_index', 0)].get('cell_type') == 'markdown'
        ]
        expected_count = len(problem_cells)
        
        # Coverage calculation
        coverage = min(100, int((real_solutions / expected_count) * 100)) if expected_count > 0 else 0
        
        # ===== CLEAR RECOMMENDATIONS =====
        
        # Case 1: No solutions at all
        if count == 0:
            quality = "none"
            issues = ["No solution cells found"]
            recommendation = "generate"
        
        # Case 2: Has solutions but they're ALL placeholders
        elif placeholder_solutions and len(placeholder_solutions) == count:
            quality = "all_placeholders"
            issues = [f"All {count} solutions are placeholders (pass, TODO, etc.)"]
            recommendation = "generate"
        
        # Case 3: Some solutions are placeholders
        elif placeholder_solutions:
            quality = "has_placeholders"
            issues = [f"{len(placeholder_solutions)}/{count} solutions are incomplete"]
            recommendation = "generate"
        
        # Case 4: Has real solutions but coverage is low
        elif coverage < 10:
            quality = "incomplete_coverage"
            issues = [f"Only {real_solutions}/{expected_count} problems have solutions ({coverage}%)"]
            recommendation = "generate"
        
        # Case 5: Good coverage, well marked
        elif len(strong_solutions) == real_solutions and coverage >= 10:
            quality = "complete"
            issues = []
            recommendation = "skip"
        
        # Case 6: Good coverage but poor markers
        elif coverage >= 10:
            quality = "complete_unmarked"
            issues = [f"{len(weak_solutions)} solutions lack BEGIN SOLUTION markers"]
            recommendation = "skip"  # Don't regenerate, just format
        
        else:
            quality = "unknown"
            issues = ["Unable to assess solution quality"]
            recommendation = "generate"
        
        return {
            "count": count,
            "real_solutions": real_solutions,
            "placeholders": len(placeholder_solutions),
            "strong_markers": len(strong_solutions),
            "coverage": coverage,
            "expected_count": expected_count,
            "quality": quality,
            "issues": issues,
            "recommendation": recommendation  # ONLY "generate" or "skip"
        }
    
    def _analyze_tests_quality(
        self, 
        cell_analysis: List[Dict[str, Any]], 
        cells: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Analyze test coverage, sophistication, and quality."""
        
        # Find test cells
        test_cells = [
        (i, analysis) for i, analysis in enumerate(cell_analysis)
        if analysis.get('purpose') == 'tests'
        ]
        
        total_assertions = 0
        hidden_tests = 0
        visible_tests = 0
        basic_tests = 0
        comprehensive_tests = 0
        
        for idx, analysis in test_cells:
            cell_idx = analysis.get('cell_index', idx)
            if cell_idx >= len(cells):
                continue
                
            cell = cells[cell_idx]
            source = ''.join(cell.get('source', []))
            source_lower = source.lower()
            
            assertion_count = source.count('assert')
            total_assertions += assertion_count
            
            if analysis.get('hidden') is True or '### BEGIN HIDDEN' in source:
                hidden_tests += 1
            else:
                visible_tests += 1
            
            edge_case_keywords = ['edge', 'boundary', 'empty', 'none', 'zero', 'negative', 'null', 'invalid']
            has_edge_cases = any(keyword in source_lower for keyword in edge_case_keywords)
            
            if assertion_count >= 3 or has_edge_cases:
                comprehensive_tests += 1
            else:
                basic_tests += 1
        
        count = len(test_cells)
        
        # Expected: 1 test per solution
        solution_count = sum(1 for a in cell_analysis if a.get('purpose') == 'solution')
        
        coverage = min(100, int((count / solution_count) * 100)) if solution_count > 0 else 0
        
        # ===== CLEAR RECOMMENDATIONS =====
        
        # Case 1: No tests
        if count == 0:
            quality = "none"
            issues = ["No test cases found"]
            recommendation = "generate"
        
        # Case 2: Very low coverage
        elif coverage < 50:
            quality = "insufficient"
            issues = [f"Only {count}/{solution_count} problems have tests ({coverage}%)"]
            recommendation = "generate"
        
        # Case 3: Moderate coverage
        elif coverage < 100:
            quality = "partial"
            issues = [f"Test coverage at {coverage}% (need 100%)"]
            recommendation = "generate"
        
        # Case 4: Full coverage
        else:
            quality = "complete"
            issues = []
            recommendation = "skip"
        
        return {
            "count": count,
            "hidden_tests": hidden_tests,
            "visible_tests": visible_tests,
            "assertion_count": total_assertions,
            "coverage": coverage,
            "quality": quality,
            "sophistication": "comprehensive" if comprehensive_tests >= basic_tests else "basic",
            "issues": issues,
            "recommendation": recommendation  # ONLY "generate" or "skip"
        }
    
    def _analyze_metadata_quality(self, cells: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Analyze nbgrader metadata completeness and correctness."""
        
        total_cells = len(cells)
        required_fields = ['grade_id', 'schema_version']
        
        cells_with_metadata = 0
        properly_configured = 0
        issues = []
        
        for i, cell in enumerate(cells):
            metadata = cell.get('metadata', {})
            nbgrader = metadata.get('nbgrader')
            
            if nbgrader is None:
                continue
            
            cells_with_metadata += 1
            
            if not isinstance(nbgrader, dict):
                issues.append(f"Cell {i}: nbgrader not a dict")
                continue
            
            missing = [f for f in required_fields if f not in nbgrader]
            if missing:
                issues.append(f"Cell {i}: Missing {', '.join(missing)}")
                continue
            
            grade_id = nbgrader.get('grade_id', '')
            schema_version = nbgrader.get('schema_version')
            
            if not grade_id or not isinstance(grade_id, str):
                issues.append(f"Cell {i}: Invalid grade_id")
                continue
            
            if not isinstance(schema_version, int) or schema_version < 3:
                issues.append(f"Cell {i}: Invalid schema_version")
                continue
            
            properly_configured += 1
        
        proper_coverage = int((properly_configured / total_cells) * 100) if total_cells > 0 else 0
        
        # ===== CLEAR RECOMMENDATIONS =====
        
        # Case 1: No metadata
        if cells_with_metadata == 0:
            quality = "none"
            recommendation = "inject"
        
        # Case 2: Complete metadata
        elif properly_configured == total_cells:
            quality = "complete"
            recommendation = "skip"
        
        # Case 3: Partial metadata
        elif proper_coverage >= 50:
            quality = "partial"
            recommendation = "inject"
        
        # Case 4: Poor metadata
        else:
            quality = "poor"
            recommendation = "inject"
        
        return {
            "present": cells_with_metadata > 0,
            "coverage": int((cells_with_metadata / total_cells) * 100) if total_cells > 0 else 0,
            "proper_coverage": proper_coverage,
            "cells_with_metadata": cells_with_metadata,
            "properly_configured": properly_configured,
            "quality": quality,
            "issues": issues[:10],
            "recommendation": recommendation  # ONLY "inject" or "skip"
        }
    
    def _analyze_formatting_quality(
        self, 
        cells: List[Dict], 
        cell_analysis: List[Dict]
    ) -> Dict[str, Any]:
        """Analyze formatting consistency and quality."""
        
        issues = []
    
        # Check for BEGIN SOLUTION markers
        missing_solution_markers = 0
        missing_hidden_markers = 0
        
        for i, cell in enumerate(cells):
            if i >= len(cell_analysis):
                continue
                
            source = "".join(cell.get("source", []))
            purpose = cell_analysis[i].get("purpose")
            
            if purpose == "solution" and "### BEGIN SOLUTION" not in source:
                missing_solution_markers += 1
            
            if purpose == "tests" and cell_analysis[i].get("hidden") and "### BEGIN HIDDEN" not in source:
                missing_hidden_markers += 1
        
        if missing_solution_markers > 0:
            issues.append(f"{missing_solution_markers} solutions missing ### BEGIN SOLUTION")
        if missing_hidden_markers > 0:
            issues.append(f"{missing_hidden_markers} hidden tests missing ### BEGIN HIDDEN")
        
        # ===== CLEAR RECOMMENDATIONS =====
        
        # If significant formatting issues
        if missing_solution_markers > 2 or missing_hidden_markers > 1:
            quality = "poor"
            recommendation = "format"
        elif missing_solution_markers > 0 or missing_hidden_markers > 0:
            quality = "moderate"
            recommendation = "format"
        else:
            quality = "good"
            recommendation = "skip"
        
        return {
            "quality": quality,
            "issues": issues,
            "recommendation": recommendation  # ONLY "format" or "skip"
        }
    
    def _assess_overall_quality(
        self, 
        problems: Dict[str, Any],
        solutions: Dict[str, Any],
        tests: Dict[str, Any],
        metadata: Dict[str, Any],
        formatting: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Assess overall notebook quality and generate actionable recommendations.
        This is the key method for intelligent planning.
        """
        
        # Component status
        has_problems = problems['count'] > 0 and problems['quality'] != "none"
        has_solutions = solutions['count'] > 0 and solutions['quality'] not in ["none", "has_placeholders"]
        has_tests = tests['count'] > 0 and tests['quality'] != "none"
        has_metadata = metadata.get('present', False)
        
        # Determine overall status
        if has_problems and has_solutions and has_tests and has_metadata:
            status = "READY_FOR_FINALIZATION"
            readiness = "high"
            next_steps = ["Validate formatting", "Validate metadata", "Write notebook"]
        elif has_problems and has_solutions and has_tests:
            status = "NEEDS_METADATA"
            readiness = "medium-high"
            next_steps = ["Inject metadata", "Validate", "Write notebook"]
        elif has_problems and has_solutions:
            status = "NEEDS_TESTS_AND_METADATA"
            readiness = "medium"
            next_steps = ["Generate tests", "Inject metadata", "Write notebook"]
        elif has_problems:
            status = "NEEDS_SOLUTIONS_TESTS_METADATA"
            readiness = "low-medium"
            next_steps = ["Generate solutions", "Generate tests", "Inject metadata", "Write"]
        elif problems['count'] == 0:
            status = "PURE_LEARNING_MATERIAL"
            readiness = "low"
            next_steps = [
                "Analyze content", "Plan assignment", "Generate problems",
                "Generate solutions", "Generate tests", "Inject metadata", "Write"
            ]
        else:
            status = "UNCLEAR_STATE"
            readiness = "unknown"
            next_steps = ["Manual investigation needed"]
        
        # Generate summary
        summary = (
            f"Problems: {problems['quality']} ({problems['count']} found) | "
            f"Solutions: {solutions['quality']} ({solutions['coverage']}% coverage) | "
            f"Tests: {tests['quality']} ({tests['coverage']}% coverage) | "
            f"Metadata: {metadata['quality']} ({metadata['proper_coverage']}% proper) | "
            f"Formatting: {formatting['quality']}"
        )
        
        # Collect recommendations from each component
        recommendations = {
            "problems": problems['recommendation'],
            "solutions": solutions['recommendation'],
            "tests": tests['recommendation'],
            "metadata": metadata['recommendation'],
            "formatting": formatting['recommendation']
        }
        
        # Collect all issues
        all_issues = (
            problems.get('issues', []) +
            solutions.get('issues', []) +
            tests.get('issues', []) +
            metadata.get('issues', []) +
            formatting.get('issues', [])
        )
        
        return {
            "status": status,
            "readiness": readiness,
            "next_steps": next_steps,
            "summary": summary,
            "recommendations": recommendations,
            "issues": all_issues[:20]  # Top 20 issues
        }
    
    # ==================== Helper Methods ====================
    
    def _prepare_notebook_content(self, notebook_data: Dict[str, Any]) -> str:
        """Format notebook content for LLM analysis."""
        
        cells = notebook_data.get("cells", [])
        content_parts = []

        for idx, cell in enumerate(cells):
            cell_type = cell.get("cell_type", "unknown")
            source = "".join(cell.get("source", []))
            
            # Truncate very long cells for token efficiency
            if len(source) > 2000:
                source = source[:2000] + "\n... (truncated)"

            content_parts.append(f"--- CELL {idx} ({cell_type.upper()}) ---")
            content_parts.append(source)
            content_parts.append("")

        return "\n".join(content_parts)
    
    def _parse_llm_response(self, response_text: str) -> List[Dict[str, Any]]:
        """Parse and validate LLM JSON response."""
        
        cleaned = response_text.strip()

        # Remove code fences
        if cleaned.startswith("```json"):
            cleaned = cleaned[7:]
        elif cleaned.startswith("```"):
            cleaned = cleaned[3:]
        if cleaned.endswith("```"):
            cleaned = cleaned[:-3]

        cleaned = cleaned.strip()

        parsed = json.loads(cleaned)

        if not isinstance(parsed, list):
            raise ValueError(f"Expected JSON array, got {type(parsed)}")

        # Validate required fields
        required_fields = [
            "cell_index", "cell_type", "purpose", "grade_type",
            "points", "is_locked", "hidden"
        ]

        for item in parsed:
            for field in required_fields:
                if field not in item:
                    raise ValueError(f"Missing required field: {field}")
            
            # Normalize hidden field
            hidden_value = item.get("hidden")
            if hidden_value is not None and not isinstance(hidden_value, bool):
                if isinstance(hidden_value, str):
                    hidden_lower = hidden_value.lower()
                    if hidden_lower == "true":
                        item["hidden"] = True
                    elif hidden_lower == "false":
                        item["hidden"] = False
                    elif hidden_lower in ["null", "none"]:
                        item["hidden"] = None

        return parsed
    
    def _parse_partial_json(
        self, 
        response_text: str, 
        notebook_data: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Attempt to parse truncated JSON response."""
        
        cleaned = response_text.strip()
        
        # Remove code fences
        if cleaned.startswith("```json"):
            cleaned = cleaned[7:]
        elif cleaned.startswith("```"):
            cleaned = cleaned[3:]
        cleaned = cleaned.strip()
        
        # Find last complete object
        last_complete = cleaned.rfind('}')
        
        if last_complete == -1:
            raise ValueError("No complete JSON objects found")
        
        truncated = cleaned[:last_complete + 1]
        
        # Add closing bracket if needed
        if not truncated.rstrip().endswith(']'):
            truncated = truncated + "\n]"
        
        parsed = json.loads(truncated)
        
        if not isinstance(parsed, list):
            raise ValueError("Not a list after truncation recovery")
        
        print(f"⚠️ Recovered {len(parsed)} cell analyses from truncated response")
        
        # Fill missing cells with basic analysis
        total_cells = len(notebook_data.get('cells', []))
        if len(parsed) < total_cells:
            cells = notebook_data.get('cells', [])
            
            for i in range(len(parsed), total_cells):
                cell = cells[i]
                cell_type = cell.get('cell_type', 'code')
                
                parsed.append({
                    "cell_index": i,
                    "cell_type": cell_type,
                    "purpose": "student_answer" if cell_type == "code" else "readonly",
                    "grade_type": "none",
                    "points": 0,
                    "is_locked": False,
                    "hidden": None,
                    "cell_id": None,
                    "reasoning": "Auto-filled (LLM response truncated)"
                })
        
        return parsed
    
    def _create_basic_analysis(self, notebook_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Create basic heuristic analysis as last resort fallback."""
        
        print("⚠️ Using basic heuristic analysis (LLM unavailable)")
        
        cells = notebook_data.get('cells', [])
        analysis = []
        
        for i, cell in enumerate(cells):
            cell_type = cell.get('cell_type', 'code')
            source = ''.join(cell.get('source', [])).lower()
            
            # Simple heuristics
            if cell_type == 'markdown':
                if any(word in source for word in ['problem', 'exercise', 'question', 'task']):
                    purpose = "description"
                else:
                    purpose = "readonly"
                grade_type = "none"
            else:  # code
                if 'assert' in source or 'test' in source:
                    purpose = "tests"
                    grade_type = "autograded"
                elif 'begin solution' in source or '# solution' in source:
                    purpose = "solution"
                    grade_type = "none"
                else:
                    purpose = "student_answer"
                    grade_type = "none"
            
            analysis.append({
                "cell_index": i,
                "cell_type": cell_type,
                "purpose": purpose,
                "grade_type": grade_type,
                "points": 0,
                "is_locked": False,
                "hidden": None,
                "cell_id": None,
                "reasoning": "Heuristic analysis (LLM fallback)"
            })
        
        return analysis