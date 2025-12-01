"""
Notebook Classifier - Detects notebook type using rule-based logic
NO LLM CALLS - Pure pattern matching and heuristics
"""

import re
from typing import Dict, Any, List, Tuple
from dataclasses import dataclass

from config import Config


@dataclass
class ClassificationResult:
    """Result of notebook classification"""
    notebook_type: str 
    confidence: float 
    reasoning: List[str] 
    metrics: Dict[str, Any] 


class NotebookClassifier:
    """
    Classifies notebooks as 'learning' or 'semi_ready' using rule-based logic
    
    Classification Strategy:
    - Learning: Teaching material, explanations, examples, no structured problems
    - Semi-ready: Has problem statements, solution structures, ready for grading
    """
    
    def __init__(self):
        """Initialize the classifier"""
        Config.validate()
        self.debug = Config.DEBUG_CLASSIFICATION
        
        self._log("📊 NotebookClassifier initialized (rule-based)")
    
    def classify(self, notebook_data: Dict[str, Any]) -> ClassificationResult:
        """
        Classify notebook type
        
        Args:
            notebook_data: Parsed notebook dictionary
            
        Returns:
            ClassificationResult with type and reasoning
        """
        self._log("\n" + "=" * 70)
        self._log("🔍 CLASSIFYING NOTEBOOK TYPE")
        self._log("=" * 70)
        
        cells = notebook_data.get("cells", [])
        
        # Calculate metrics
        metrics = self._calculate_metrics(cells)
        
        # Make decision based on metrics
        notebook_type, confidence, reasoning = self._make_decision(metrics)
        
        self._log("\n" + "=" * 70)
        self._log(f"✅ CLASSIFICATION RESULT: {notebook_type.upper()}")
        self._log(f"   Confidence: {confidence:.2%}")
        self._log("=" * 70)
        
        return ClassificationResult(
            notebook_type=notebook_type,
            confidence=confidence,
            reasoning=reasoning,
            metrics=metrics
        )
    
    def _calculate_metrics(self, cells: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Calculate all classification metrics"""
        
        self._log("\n📊 Calculating metrics...")
        
        metrics = {
            "total_cells": len(cells),
            "markdown_cells": 0,
            "code_cells": 0,
            
            "problem_statements": 0,
            "problem_patterns": [],
            
            "solution_markers": 0,
            "solution_cells": 0,
            "placeholder_cells": 0,
            
            "teaching_keywords": 0,
            "teaching_cells": 0,
            
            "example_code_cells": 0,
            
            "has_nbgrader_metadata": False,
            "nbgrader_cell_count": 0,
            
            "has_structured_problems": False,
            "problem_numbering": [],
            
            "markdown_ratio": 0.0,
            "teaching_ratio": 0.0,
        }
        
        for idx, cell in enumerate(cells):
            cell_type = cell.get("cell_type", "")
            
            if cell_type == "markdown":
                metrics["markdown_cells"] += 1
                self._analyze_markdown_cell(cell, metrics, idx)
            elif cell_type == "code":
                metrics["code_cells"] += 1
                self._analyze_code_cell(cell, metrics, idx)
        
        if metrics["total_cells"] > 0:
            metrics["markdown_ratio"] = metrics["markdown_cells"] / metrics["total_cells"]
        
        if metrics["markdown_cells"] > 0:
            metrics["teaching_ratio"] = metrics["teaching_cells"] / metrics["markdown_cells"]
        
        metrics["has_structured_problems"] = self._has_structured_problems(
            metrics["problem_patterns"]
        )
        
        self._log_metrics(metrics)
        
        return metrics
    
    def _analyze_markdown_cell(
        self, 
        cell: Dict[str, Any], 
        metrics: Dict[str, Any],
        idx: int
    ):
        """Analyze markdown cell for classification indicators"""
        
        source = self._get_cell_source(cell)
        source_lower = source.lower()
        
        for keyword in Config.PROBLEM_STATEMENT_KEYWORDS:
            if keyword in source_lower:
                metrics["problem_statements"] += 1
                metrics["problem_patterns"].append({
                    "cell_index": idx,
                    "keyword": keyword,
                    "snippet": source[:100]
                })
                break 
        teaching_found = False
        for keyword in Config.TEACHING_KEYWORDS:
            if keyword in source_lower:
                teaching_found = True
                metrics["teaching_keywords"] += 1
        
        if teaching_found:
            metrics["teaching_cells"] += 1
        
        numbering_patterns = [
            r'(?:problem|question|exercise|task)\s*[:#]?\s*(\d+)',
            r'(\d+)\s*[.)]\s*(?:problem|question|exercise)',
        ]
        
        for pattern in numbering_patterns:
            matches = re.findall(pattern, source_lower, re.IGNORECASE)
            if matches:
                metrics["problem_numbering"].extend(matches)
    
    def _analyze_code_cell(
        self, 
        cell: Dict[str, Any], 
        metrics: Dict[str, Any],
        idx: int
    ):
        """Analyze code cell for classification indicators"""
        
        source = self._get_cell_source(cell)
        
        for pattern in Config.SOLUTION_MARKER_PATTERNS:
            if re.search(pattern, source, re.IGNORECASE):
                metrics["solution_markers"] += 1
                break 
        if self._is_solution_cell(source):
            metrics["solution_cells"] += 1
        
        if self._has_placeholder(source):
            metrics["placeholder_cells"] += 1
        
        for indicator in Config.EXAMPLE_CODE_INDICATORS:
            if indicator.lower() in source.lower():
                metrics["example_code_cells"] += 1
                break
        
        metadata = cell.get("metadata", {})
        if "nbgrader" in metadata:
            metrics["has_nbgrader_metadata"] = True
            metrics["nbgrader_cell_count"] += 1
    
    def _make_decision(
        self, 
        metrics: Dict[str, Any]
    ) -> Tuple[str, float, List[str]]:
        """
        Make classification decision based on metrics
        
        Returns:
            (notebook_type, confidence, reasoning)
        """
        
        self._log("\n🤔 Making classification decision...")
        
        reasoning = []
        score_learning = 0.0
        score_semi_ready = 0.0
        
        # ====================================================================
        # RULE 1: Has NBGrader metadata → Semi-ready (strong indicator)
        # ====================================================================
        if metrics["has_nbgrader_metadata"]:
            score_semi_ready += 30
            reasoning.append(
                f"Has {metrics['nbgrader_cell_count']} cells with nbgrader metadata (strong semi-ready indicator)"
            )
        
        # ====================================================================
        # RULE 2: Problem statements (strong semi-ready indicator)
        # ====================================================================
        if metrics["problem_statements"] >= Config.MIN_PROBLEMS_FOR_SEMI_READY:
            score_semi_ready += 25
            reasoning.append(
                f"Found {metrics['problem_statements']} problem statement(s)"
            )
        else:
            score_learning += 10
            reasoning.append(
                f"No clear problem statements found"
            )
        
        # ====================================================================
        # RULE 3: Structured problem numbering (semi-ready indicator)
        # ====================================================================
        if metrics["has_structured_problems"]:
            score_semi_ready += 20
            reasoning.append(
                f"Has structured problem numbering: {set(metrics['problem_numbering'])}"
            )
        
        # ====================================================================
        # RULE 4: Solution markers (semi-ready indicator)
        # ====================================================================
        if metrics["solution_markers"] >= Config.MIN_SOLUTION_MARKERS:
            score_semi_ready += 20
            reasoning.append(
                f"Found {metrics['solution_markers']} solution marker(s) (BEGIN SOLUTION, etc.)"
            )
        
        # ====================================================================
        # RULE 5: Placeholder code (semi-ready indicator)
        # ====================================================================
        if metrics["placeholder_cells"] > 0:
            score_semi_ready += 15
            reasoning.append(
                f"Found {metrics['placeholder_cells']} placeholder(s) (YOUR CODE HERE, NotImplementedError)"
            )
        
        # ====================================================================
        # RULE 6: Teaching content ratio (learning indicator)
        # ====================================================================
        if metrics["teaching_ratio"] > Config.MAX_TEACHING_RATIO:
            score_learning += 25
            reasoning.append(
                f"High teaching content ratio: {metrics['teaching_ratio']:.1%} of markdown cells"
            )
        
        # ====================================================================
        # RULE 7: Example code (learning indicator)
        # ====================================================================
        if metrics["example_code_cells"] > 0:
            score_learning += 15
            reasoning.append(
                f"Found {metrics['example_code_cells']} example code cell(s)"
            )
        
        # ====================================================================
        # RULE 8: Teaching keywords (learning indicator)
        # ====================================================================
        if metrics["teaching_keywords"] > 5:
            score_learning += 20
            reasoning.append(
                f"High density of teaching keywords: {metrics['teaching_keywords']} occurrences"
            )
        
        # ====================================================================
        # RULE 9: Markdown ratio (learning indicator if very high)
        # ====================================================================
        if metrics["markdown_ratio"] > 0.6:
            score_learning += 10
            reasoning.append(
                f"High markdown ratio: {metrics['markdown_ratio']:.1%}"
            )
        
        # ====================================================================
        # RULE 10: Solution cells without markers (ambiguous)
        # ====================================================================
        if metrics["solution_cells"] > 0 and metrics["solution_markers"] == 0:
            # Has code but no markers - could be either
            score_semi_ready += 5
            reasoning.append(
                f"Has {metrics['solution_cells']} solution-like cell(s) but no markers (ambiguous)"
            )
        
        # ====================================================================
        # DECISION LOGIC
        # ====================================================================
        
        total_score = score_learning + score_semi_ready
        
        if total_score == 0:
            # Default to learning if no clear indicators
            notebook_type = "learning"
            confidence = 0.5
            reasoning.append("⚠️  No clear indicators found, defaulting to learning notebook")
        elif score_semi_ready > score_learning:
            notebook_type = "semi_ready"
            confidence = score_semi_ready / total_score
        else:
            notebook_type = "learning"
            confidence = score_learning / total_score
        
        # Log decision process
        self._log(f"\n   Learning score: {score_learning:.1f}")
        self._log(f"   Semi-ready score: {score_semi_ready:.1f}")
        self._log(f"   → Decision: {notebook_type} (confidence: {confidence:.2%})")
        
        return notebook_type, confidence, reasoning
    
    # ========================================================================
    # HELPER METHODS
    # ========================================================================
    
    def _has_structured_problems(self, problem_patterns: List[Dict]) -> bool:
        """Check if problems are numbered/structured"""
        if len(problem_patterns) < 2:
            return False
        
        # Extract unique problem numbers
        numbers = set()
        for pattern in problem_patterns:
            # Try to extract number from snippet
            match = re.search(r'(\d+)', pattern.get("snippet", ""))
            if match:
                numbers.add(int(match.group(1)))
        
        # Check if we have sequential numbering
        if len(numbers) >= 2:
            sorted_nums = sorted(numbers)
            # Check if mostly sequential (allows gaps)
            return sorted_nums[-1] - sorted_nums[0] == len(sorted_nums) - 1
        
        return False
    
    def _is_solution_cell(self, source: str) -> bool:
        """Check if code cell looks like a solution"""
        
        # Has function or class definition
        has_def = bool(re.search(r'^\s*def\s+\w+\s*\(', source, re.MULTILINE))
        has_class = bool(re.search(r'^\s*class\s+\w+', source, re.MULTILINE))
        
        if not (has_def or has_class):
            return False
        
        # Has some implementation (not just placeholder)
        non_comment_lines = [
            line.strip() 
            for line in source.split('\n') 
            if line.strip() and not line.strip().startswith('#')
        ]
        
        return len(non_comment_lines) > 2  # More than just def + pass
    
    def _has_placeholder(self, source: str) -> bool:
        """Check if cell has placeholder code"""
        
        placeholders = [
            "YOUR CODE HERE",
            "NotImplementedError",
            "raise NotImplementedError()",
            "# TODO",
            "pass  # YOUR CODE"
        ]
        
        for placeholder in placeholders:
            if placeholder in source:
                return True
        
        return False
    
    def _get_cell_source(self, cell: Dict[str, Any]) -> str:
        """Get cell source as string"""
        source = cell.get("source", "")
        if isinstance(source, list):
            return "".join(source)
        return str(source)
    
    def _log_metrics(self, metrics: Dict[str, Any]):
        """Log calculated metrics"""
        
        self._log("\n   Metrics calculated:")
        self._log(f"   • Total cells: {metrics['total_cells']}")
        self._log(f"   • Markdown: {metrics['markdown_cells']} ({metrics['markdown_ratio']:.1%})")
        self._log(f"   • Code: {metrics['code_cells']}")
        self._log(f"   • Problem statements: {metrics['problem_statements']}")
        self._log(f"   • Solution markers: {metrics['solution_markers']}")
        self._log(f"   • Solution cells: {metrics['solution_cells']}")
        self._log(f"   • Placeholder cells: {metrics['placeholder_cells']}")
        self._log(f"   • Teaching cells: {metrics['teaching_cells']} ({metrics['teaching_ratio']:.1%})")
        self._log(f"   • Example code: {metrics['example_code_cells']}")
        self._log(f"   • NBGrader metadata: {metrics['has_nbgrader_metadata']}")
        self._log(f"   • Structured problems: {metrics['has_structured_problems']}")
    
    def _log(self, msg: str):
        """Log message if debug enabled"""
        if self.debug:
            print(msg)