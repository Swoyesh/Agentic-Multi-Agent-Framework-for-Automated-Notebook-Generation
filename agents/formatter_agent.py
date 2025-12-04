"""
Formatter Agent - Fixed version
Handles existing markers correctly and avoids duplication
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
    standardize_markdown: bool = False


class FormatterAgent:
    """
    Formats notebook cells for nbgrader compatibility
    Fixed to handle existing markers correctly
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
                purpose="description",
                standardize_markdown=True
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
            "markdown_standardized": 0,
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
        elif rule.cell_type == "markdown":
            source = self._format_markdown_cell(source, rule, stats)
        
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
        
        # 1. Clean code (remove extra whitespace, standardize)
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
    
    def _format_markdown_cell(
        self,
        source: str,
        rule: FormattingRule,
        stats: Dict[str, int]
    ) -> str:
        """Format markdown cell content"""
        
        if rule.standardize_markdown:
            source = self._standardize_markdown(source)
            stats["markdown_standardized"] += 1
        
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
        Fix solution markers - handle all cases:
        1. No markers → add them
        2. Only BEGIN → add END
        3. Only END → add BEGIN
        4. Both present but misplaced → fix them
        5. Typos (BEGIN SOLUTIO) → fix them
        """
        
        # Flexible patterns to catch typos
        begin_pattern = r'###\s*BEGIN\s+SOLUT\w*'  # Catches SOLUTION, SOLUTIO, etc.
        end_pattern = r'###\s*END\s+SOLUT\w*'
        
        has_begin = bool(re.search(begin_pattern, source, re.IGNORECASE))
        has_end = bool(re.search(end_pattern, source, re.IGNORECASE))
        
        # Case 1: Both markers present and correct
        if has_begin and has_end:
            # Check if they're properly placed (not nested or duplicated)
            begin_count = len(re.findall(begin_pattern, source, re.IGNORECASE))
            end_count = len(re.findall(end_pattern, source, re.IGNORECASE))
            
            if begin_count == 1 and end_count == 1:
                # Fix any typos in marker names
                source = re.sub(begin_pattern, '### BEGIN SOLUTION', source, flags=re.IGNORECASE)
                source = re.sub(end_pattern, '### END SOLUTION', source, flags=re.IGNORECASE)
                print("   ✓ Solution markers already present and correct")
                return source
            else:
                # Multiple markers - remove all and re-add correctly
                print(f"   ⚠️  Found {begin_count} BEGIN and {end_count} END markers, fixing...")
                source = re.sub(begin_pattern, '', source, flags=re.IGNORECASE)
                source = re.sub(end_pattern, '', source, flags=re.IGNORECASE)
                has_begin = False
                has_end = False
                stats["solution_markers_fixed"] += 1
        
        # Case 2: Only BEGIN, missing END
        if has_begin and not has_end:
            print("   → Missing END SOLUTION, adding...")
            # Add END at the end of the code
            source = source.rstrip() + "\n### END SOLUTION\n"
            stats["solution_markers_added"] += 1
            return source
        
        # Case 3: Only END, missing BEGIN  
        if has_end and not has_begin:
            print("   → Missing BEGIN SOLUTION, adding...")
            # Find where to insert BEGIN (after function def or at start)
            lines = source.split("\n")
            insert_pos = 0
            
            for i, line in enumerate(lines):
                if re.match(r'^\s*(def|class)\s+', line):
                    insert_pos = i + 1
                    break
            
            if insert_pos > 0:
                lines.insert(insert_pos, "### BEGIN SOLUTION")
                source = "\n".join(lines)
            else:
                source = "### BEGIN SOLUTION\n" + source
            
            stats["solution_markers_added"] += 1
            return source
        
        # Case 4: No markers at all - add both
        print("   → Adding BEGIN/END SOLUTION markers...")
        lines = source.split("\n")
        
        # Find function/class definition
        def_line_idx = None
        for i, line in enumerate(lines):
            # Skip task markers
            if '###' in line and 'Task' in line:
                continue
            if re.match(r'^\s*(def|class)\s+', line):
                def_line_idx = i
                break
        
        if def_line_idx is not None:
            # Insert markers around function body
            before = lines[:def_line_idx + 1]
            after = lines[def_line_idx + 1:]
            
            # Remove trailing empty lines
            while after and not after[-1].strip():
                after.pop()
            
            result = before + ["### BEGIN SOLUTION"] + after + ["### END SOLUTION"]
            source = "\n".join(result) + "\n"
        else:
            # No function found - check if there's actual code vs just variable assignment
            has_code = any(
                line.strip() and 
                not line.strip().startswith('#') and 
                not line.strip().startswith('###') and
                '=' in line or 'def ' in line or 'class ' in line or 'import ' in line
                for line in lines
            )
            
            if has_code:
                # Find first non-comment, non-empty line
                first_code_idx = 0
                for i, line in enumerate(lines):
                    if line.strip() and not line.strip().startswith('#') and not line.strip().startswith('###'):
                        first_code_idx = i
                        break
                
                # Insert BEGIN before first real code line
                before = lines[:first_code_idx]
                after = lines[first_code_idx:]
                
                # Remove trailing empty lines
                while after and not after[-1].strip():
                    after.pop()
                
                result = before + ["### BEGIN SOLUTION"] + after + ["### END SOLUTION"]
                source = "\n".join(result) + "\n"
            else:
                # Just wrap everything
                source = f"### BEGIN SOLUTION\n{source.rstrip()}\n### END SOLUTION\n"
        
        stats["solution_markers_added"] += 1
        return source
    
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
    
    def _add_test_markers(self, source: str, stats: Dict[str, int]) -> str:
        """Add BEGIN HIDDEN TESTS / END HIDDEN TESTS markers if missing"""
        
        # Check if markers already exist
        if "### BEGIN HIDDEN TESTS" in source:
            print("   ✓ Test markers already present")
            return source
        
        # Split tests into visible and hidden
        lines = source.split("\n")
        
        # Find assertions
        assert_indices = [
            i for i, line in enumerate(lines) 
            if re.match(r'^\s*assert\s+', line)
        ]
        
        if len(assert_indices) < 2:
            # Not enough tests to split, mark all as hidden
            wrapped = f"### BEGIN HIDDEN TESTS\n{source.rstrip()}\n### END HIDDEN TESTS\n"
            stats["test_markers_added"] += 1
            print("   ✓ Added test markers (all hidden)")
            return wrapped
        
        # Keep first assertion visible, rest hidden
        split_idx = assert_indices[1]
        
        visible_lines = lines[:split_idx]
        hidden_lines = lines[split_idx:]
        
        visible = "\n".join(visible_lines)
        hidden = "\n".join(hidden_lines)
        
        formatted = f"{visible}\n### BEGIN HIDDEN TESTS\n{hidden}\n### END HIDDEN TESTS\n"
        stats["test_markers_added"] += 1
        print("   ✓ Added test markers (split visible/hidden)")
        
        return formatted
    
    # ========================================================================
    # MARKDOWN FORMATTING METHODS
    # ========================================================================
    
    def _standardize_markdown(self, source: str) -> str:
        """Standardize markdown formatting"""
        
        lines = source.split("\n")
        formatted_lines = []
        
        for line in lines:
            # Ensure space after # in headers
            if line.startswith("#"):
                match = re.match(r'^(#+)(\S.*)', line)
                if match:
                    hashes, content = match.groups()
                    line = f"{hashes} {content}"
            
            formatted_lines.append(line)
        
        return "\n".join(formatted_lines)
    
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