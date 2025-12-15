"""
Formatter Agent - Final Fixed Version
Simple, robust approach: Remove ALL markers, then add exactly ONE pair
"""

import re
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass

from config import Config


@dataclass
class FormattingRule:
    """Rules for formatting different cell types"""
    cell_type: str
    purpose: str
    add_solution_markers: bool = False
    add_placeholders: bool = False
    add_test_markers: bool = False
    clean_code: bool = True


class FormatterAgent:
    """
    Formats notebook cells for nbgrader compatibility
    Guarantees exactly ONE pair of markers per cell
    """
    
    def __init__(self):
        """Initialize the formatter agent"""
        Config.validate()
        self.debug = Config.DEBUG
        
        # Formatting rules for different cell purposes
        self.rules = {
            "solution": FormattingRule(
                cell_type="code",
                purpose="solution",
                add_solution_markers=True,
                add_placeholders=False,
                clean_code=True
            ),
            "tests": FormattingRule(
                cell_type="code",
                purpose="tests",
                add_test_markers=True,
                clean_code=True
            ),
            "student_answer": FormattingRule(
                cell_type="code",
                purpose="student_answer",
                add_placeholders=True,
                clean_code=True
            ),
            "readonly": FormattingRule(
                cell_type="code",
                purpose="readonly",
                clean_code=True
            ),
            "description": FormattingRule(
                cell_type="markdown",
                purpose="description"
            ),
        }
        
        self._log(f"🎨 FormatterAgent initialized")
    
    def format_notebook(
        self, 
        notebook_data: Dict[str, Any],
        metadata_plan: List[Dict[str, Any]]
    ) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        """Format entire notebook according to nbgrader standards"""
        
        print("\n🎨 Starting notebook formatting...")
        print("=" * 70)
        
        cells = notebook_data.get("cells", [])
        formatted_cells = []
        
        # Create metadata lookup
        metadata_by_index = {
            int(item["cell_index"]): item 
            for item in metadata_plan 
            if "cell_index" in item
        }
        
        stats = {
            "total_cells": len(cells),
            "formatted_cells": 0,
            "solution_markers_added": 0,
            "solution_markers_fixed": 0,
            "placeholders_added": 0,
            "test_markers_added": 0,
            "code_cleaned": 0,
            "skipped": 0
        }
        
        for idx, cell in enumerate(cells):
            metadata = metadata_by_index.get(idx, {})
            purpose = metadata.get("purpose", "unknown")
            
            print(f"\n📍 Cell {idx}: {purpose}")
            
            # Get formatting rule
            rule = self.rules.get(purpose)
            
            if not rule:
                print(f"   ⚠️  No formatting rule for '{purpose}', skipping")
                formatted_cells.append(cell)
                stats["skipped"] += 1
                continue
            
            # Format cell
            formatted_cell = self._format_cell(cell, rule, metadata, stats)
            formatted_cells.append(formatted_cell)
            stats["formatted_cells"] += 1
        
        # Create formatted notebook
        formatted_notebook = notebook_data.copy()
        formatted_notebook["cells"] = formatted_cells
        
        # Create report
        report = {
            "success": True,
            "statistics": stats,
            "formatting_rules_applied": len([r for r in self.rules.values()])
        }
        
        print("\n" + "=" * 70)
        print("✅ FORMATTING COMPLETE")
        print(f"   Total cells: {stats['total_cells']}")
        print(f"   Formatted: {stats['formatted_cells']}")
        print(f"   Solution markers: added {stats['solution_markers_added']}, fixed {stats['solution_markers_fixed']}")
        print(f"   Placeholders: {stats['placeholders_added']}")
        print(f"   Test markers: {stats['test_markers_added']}")
        print("=" * 70)
        
        return formatted_notebook, report
    
    def _format_cell(
        self,
        cell: Dict[str, Any],
        rule: FormattingRule,
        metadata: Dict[str, Any],
        stats: Dict[str, int]
    ) -> Dict[str, Any]:
        """Format a single cell according to rule"""
        
        formatted_cell = cell.copy()
        source = self._get_cell_source_str(cell)
        
        # Apply formatting based on rule
        if rule.cell_type == "code":
            source = self._format_code_cell(source, rule, metadata, stats)
        
        # Update cell source
        formatted_cell["source"] = source.split("\n") if isinstance(cell.get("source"), list) else source
        
        return formatted_cell
    
    def _format_code_cell(
        self,
        source: str,
        rule: FormattingRule,
        metadata: Dict[str, Any],
        stats: Dict[str, int]
    ) -> str:
        """Format code cell content"""
        
        # 1. Clean code
        if rule.clean_code:
            source = self._clean_code(source)
            stats["code_cleaned"] += 1
        
        # 2. Add solution markers
        if rule.add_solution_markers:
            source = self._fix_solution_markers(source, stats)
        
        # 3. Add placeholders
        if rule.add_placeholders:
            source = self._add_placeholders(source, stats)
        
        # 4. Add test markers
        if rule.add_test_markers:
            source = self._add_test_markers(source, stats)
        
        return source
    
    # ========================================================================
    # CODE FORMATTING METHODS
    # ========================================================================
    
    def _clean_code(self, source: str) -> str:
        """Clean code formatting"""
        
        lines = source.split("\n")
        cleaned_lines = []
        
        for line in lines:
            # Remove trailing whitespace
            line = line.rstrip()
            cleaned_lines.append(line)
        
        # Remove excessive blank lines (max 2 consecutive)
        result = []
        blank_count = 0
        
        for line in cleaned_lines:
            if not line.strip():
                blank_count += 1
                if blank_count <= 2:
                    result.append(line)
            else:
                blank_count = 0
                result.append(line)
        
        # Ensure single newline at end
        code = "\n".join(result).rstrip() + "\n"
        
        return code
    
    def _fix_solution_markers(self, source: str, stats: Dict[str, int]) -> str:
        """
        STRATEGY: Fix markers IN PLACE (preserve positions)
        1. Replace incomplete/typo markers with correct ones at same position
        2. Only add missing markers if they don't exist
        """
        
        lines = source.split("\n")
        
        # STEP 1: Fix incomplete markers IN PLACE
        begin_marker_idx = None
        end_marker_idx = None
        fixed_count = 0
        
        for i, line in enumerate(lines):
            if self._is_solution_marker(line):
                line_upper = line.upper().strip()
                
                # Check if it's a BEGIN marker
                if 'BEGIN' in line_upper:
                    if begin_marker_idx is None:
                        # First BEGIN marker - fix it in place
                        lines[i] = "### BEGIN SOLUTION"
                        begin_marker_idx = i
                        print(f"   ✓ Fixed BEGIN marker at line {i + 1}: {line.strip()} → ### BEGIN SOLUTION")
                        fixed_count += 1
                    else:
                        # Duplicate BEGIN marker - remove it
                        lines[i] = ""
                        print(f"   → Removed duplicate BEGIN at line {i + 1}")
                        fixed_count += 1
                
                # Check if it's an END marker
                elif 'END' in line_upper:
                    if end_marker_idx is None:
                        # First END marker - fix it in place
                        lines[i] = "### END SOLUTION"
                        end_marker_idx = i
                        print(f"   ✓ Fixed END marker at line {i + 1}: {line.strip()} → ### END SOLUTION")
                        fixed_count += 1
                    else:
                        # Duplicate END marker - remove it
                        lines[i] = ""
                        print(f"   → Removed duplicate END at line {i + 1}")
                        fixed_count += 1
        
        if fixed_count > 0:
            stats["solution_markers_fixed"] += 1
        
        # Remove empty lines that were duplicates
        lines = [line for line in lines if line != ""]
        
        # STEP 2: Add missing markers ONLY if they don't exist
        if begin_marker_idx is None:
            # No BEGIN marker found - add one
            insert_idx = self._find_solution_begin_position(lines)
            lines.insert(insert_idx, "### BEGIN SOLUTION")
            print(f"   ✓ Added missing BEGIN SOLUTION at line {insert_idx + 1}")
            stats["solution_markers_added"] += 1
        
        if end_marker_idx is None:
            # No END marker found - add one
            insert_idx = self._find_solution_end_position(lines)
            lines.insert(insert_idx, "### END SOLUTION")
            print(f"   ✓ Added missing END SOLUTION at line {insert_idx + 1}")
            if begin_marker_idx is None:
                stats["solution_markers_added"] += 1
        
        return "\n".join(lines) + "\n"
    
    def _add_test_markers(self, source: str, stats: Dict[str, int]) -> str:
        """
        STRATEGY: Fix markers IN PLACE (preserve positions)
        1. Replace incomplete/typo markers with correct ones at same position
        2. Only add missing markers if they don't exist
        """
        
        lines = source.split("\n")
        
        # STEP 1: Fix incomplete markers IN PLACE
        begin_marker_idx = None
        end_marker_idx = None
        fixed_count = 0
        
        for i, line in enumerate(lines):
            if self._is_test_marker(line):
                line_upper = line.upper().strip()
                
                # Check if it's a BEGIN marker
                if 'BEGIN' in line_upper:
                    if begin_marker_idx is None:
                        # First BEGIN marker - fix it in place
                        lines[i] = "### BEGIN HIDDEN TESTS"
                        begin_marker_idx = i
                        print(f"   ✓ Fixed BEGIN test marker at line {i + 1}: {line.strip()} → ### BEGIN HIDDEN TESTS")
                        fixed_count += 1
                    else:
                        # Duplicate BEGIN marker - remove it
                        lines[i] = ""
                        print(f"   → Removed duplicate BEGIN test marker at line {i + 1}")
                        fixed_count += 1
                
                # Check if it's an END marker
                elif 'END' in line_upper:
                    if end_marker_idx is None:
                        # First END marker - fix it in place
                        lines[i] = "### END HIDDEN TESTS"
                        end_marker_idx = i
                        print(f"   ✓ Fixed END test marker at line {i + 1}: {line.strip()} → ### END HIDDEN TESTS")
                        fixed_count += 1
                    else:
                        # Duplicate END marker - remove it
                        lines[i] = ""
                        print(f"   → Removed duplicate END test marker at line {i + 1}")
                        fixed_count += 1
        
        # Remove empty lines that were duplicates
        lines = [line for line in lines if line != ""]
        
        # STEP 2: Add missing markers ONLY if they don't exist
        if begin_marker_idx is None:
            # No BEGIN marker found - add one
            insert_idx = self._find_test_begin_position(lines)
            lines.insert(insert_idx, "### BEGIN HIDDEN TESTS")
            print(f"   ✓ Added missing BEGIN HIDDEN TESTS at line {insert_idx + 1}")
            stats["test_markers_added"] += 1
        
        if end_marker_idx is None:
            # No END marker found - add one
            insert_idx = self._find_test_end_position(lines)
            lines.insert(insert_idx, "### END HIDDEN TESTS")
            print(f"   ✓ Added missing END HIDDEN TESTS at line {insert_idx + 1}")
            if begin_marker_idx is None:
                stats["test_markers_added"] += 1
        
        return "\n".join(lines) + "\n"
    
    # ========================================================================
    # MARKER DETECTION
    # ========================================================================
    
    def _is_solution_marker(self, line: str) -> bool:
        """Check if line is ANY type of solution marker (complete or incomplete)"""
        line_upper = line.upper().strip()
        
        if '###' not in line:
            return False
        
        # Check for BEGIN variants
        if 'BEGIN' in line_upper:
            # Check for any solution-related word
            solution_words = ['SOL', 'SOLU', 'SOLUTION', 'OLUTION', 'SUTION']
            if any(word in line_upper for word in solution_words):
                return True
        
        # Check for END variants
        if 'END' in line_upper:
            # Check for any solution-related word
            solution_words = ['SOL', 'SOLU', 'SOLUTION', 'OLUTION', 'SUTION']
            if any(word in line_upper for word in solution_words):
                return True
        
        return False
    
    def _is_test_marker(self, line: str) -> bool:
        """Check if line is ANY type of test marker (complete or incomplete)"""
        line_upper = line.upper().strip()
        
        if '###' not in line:
            return False
        
        # Check for BEGIN HIDDEN TESTS variants
        if 'BEGIN' in line_upper:
            test_words = ['HID', 'HIDDEN', 'TEST', 'TES', 'HIEN']
            if any(word in line_upper for word in test_words):
                return True
        
        # Check for END HIDDEN TESTS variants
        if 'END' in line_upper:
            test_words = ['HID', 'HIDDEN', 'TEST', 'TES', 'STS', 'HIEN']
            if any(word in line_upper for word in test_words):
                return True
        
        return False
    
    # ========================================================================
    # MARKER POSITION FINDING
    # ========================================================================
    
    def _find_solution_begin_position(self, lines: List[str]) -> int:
        """
        Find where to insert ### BEGIN SOLUTION
        Priority:
        1. After variable assignment (var = None)
        2. After function/class definition
        3. After task marker
        4. At first non-comment line
        """
        
        # Look for variable = None pattern
        for i, line in enumerate(lines):
            if self._is_task_marker(line):
                continue
            if re.match(r'^\s*\w+\s*=\s*None\s*$', line):
                print(f"   → Found variable assignment at line {i + 1}")
                return i + 1
        
        # Look for function/class definition
        for i, line in enumerate(lines):
            if self._is_task_marker(line):
                continue
            if re.match(r'^\s*(def|class)\s+', line):
                print(f"   → Found function/class at line {i + 1}")
                return i + 1
        
        # Look for position after task marker
        for i, line in enumerate(lines):
            if self._is_task_marker(line):
                # Insert after task marker
                print(f"   → Found task marker at line {i + 1}")
                return i + 1
        
        # Find first non-comment, non-blank line
        for i, line in enumerate(lines):
            if line.strip() and not line.strip().startswith('#'):
                print(f"   → Inserting at first code line {i + 1}")
                return i
        
        return 0
    
    def _find_solution_end_position(self, lines: List[str]) -> int:
        """
        Find where to insert ### END SOLUTION
        Position: At the end of solution code (before trailing blanks)
        """
        
        end_idx = len(lines)
        
        # Skip trailing blank lines
        while end_idx > 0 and not lines[end_idx - 1].strip():
            end_idx -= 1
        
        print(f"   → Will insert END at line {end_idx + 1}")
        return end_idx
    
    def _find_test_begin_position(self, lines: List[str]) -> int:
        """
        Find where to insert ### BEGIN HIDDEN TESTS
        Position: Before first assertion (or at start if no assertions)
        """
        
        # Find first assertion
        for i, line in enumerate(lines):
            if re.match(r'^\s*assert\s+', line):
                # Check if this is the first or second assertion
                # For first assertion, we might want to keep it visible
                # Count assertions before this
                assertions_before = sum(1 for j in range(i) if re.match(r'^\s*assert\s+', lines[j]))
                
                if assertions_before == 0:
                    # This is first assertion - check if there are more
                    assertions_after = sum(1 for j in range(i + 1, len(lines)) if re.match(r'^\s*assert\s+', lines[j]))
                    
                    if assertions_after > 0:
                        # Keep first assertion visible, start hidden at second
                        for j in range(i + 1, len(lines)):
                            if re.match(r'^\s*assert\s+', lines[j]):
                                print(f"   → First assertion visible, starting hidden at line {j + 1}")
                                return j
                    else:
                        # Only one assertion, wrap it
                        print(f"   → Single assertion, wrapping at line {i + 1}")
                        return i
        
        # No assertions found, start at beginning
        print(f"   → No assertions, wrapping all content")
        return 0
    
    def _find_test_end_position(self, lines: List[str]) -> int:
        """
        Find where to insert ### END HIDDEN TESTS
        Position: At the end (before trailing blanks)
        """
        
        end_idx = len(lines)
        
        # Skip trailing blank lines
        while end_idx > 0 and not lines[end_idx - 1].strip():
            end_idx -= 1
        
        print(f"   → Will insert END HIDDEN TESTS at line {end_idx + 1}")
        return end_idx
    
    def _is_task_marker(self, line: str) -> bool:
        """Check if line is a task marker"""
        return bool(re.match(r'^\s*###.*(Task|Ex-)', line))
    
    # ========================================================================
    # PLACEHOLDER METHODS
    # ========================================================================
    
    def _add_placeholders(self, source: str, stats: Dict[str, int]) -> str:
        """Add placeholders (YOUR CODE HERE, NotImplementedError)"""
        
        # Check if placeholders already exist
        if "YOUR CODE HERE" in source or "NotImplementedError" in source:
            print("   ✓ Placeholders already present")
            return source
        
        # For solution cells, add placeholder before BEGIN SOLUTION
        if "### BEGIN SOLUTION" in source:
            placeholder = "# YOUR CODE HERE\nraise NotImplementedError()\n"
            source = source.replace(
                "### BEGIN SOLUTION",
                f"{placeholder}### BEGIN SOLUTION"
            )
            stats["placeholders_added"] += 1
            print("   ✓ Added placeholders before solution")
            return source
        
        # For student_answer cells, replace content with placeholder
        lines = source.split("\n")
        
        # Find function/class definition
        def_line_idx = None
        for i, line in enumerate(lines):
            if re.match(r'^\s*(def|class)\s+', line):
                def_line_idx = i
                break
        
        if def_line_idx is not None:
            # Keep definition, replace implementation
            definition = lines[def_line_idx]
            indent = len(definition) - len(definition.lstrip())
            placeholder_indent = " " * (indent + 4)
            
            new_lines = lines[:def_line_idx + 1]
            new_lines.append(f"{placeholder_indent}# YOUR CODE HERE")
            new_lines.append(f"{placeholder_indent}raise NotImplementedError()")
            
            source = "\n".join(new_lines) + "\n"
            stats["placeholders_added"] += 1
            print("   ✓ Replaced implementation with placeholder")
        else:
            # No function/class, just add placeholder
            source = "# YOUR CODE HERE\nraise NotImplementedError()\n"
            stats["placeholders_added"] += 1
            print("   ✓ Added placeholder")
        
        return source
    
    # ========================================================================
    # HELPER METHODS
    # ========================================================================
    
    def _get_cell_source_str(self, cell: Dict[str, Any]) -> str:
        """Get cell source as string"""
        source = cell.get("source", "")
        return "".join(source) if isinstance(source, list) else str(source)
    
    def _log(self, msg: str):
        """Log message if debug enabled"""
        if self.debug:
            print(msg)