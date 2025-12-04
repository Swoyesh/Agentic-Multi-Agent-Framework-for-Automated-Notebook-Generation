import json
from typing import Dict, Any, List
from pathlib import Path


class NotebookWriter:
    """Writer for Jupyter notebooks"""

    def __init__(self):
        """Initialize the writer"""
        pass

    def write(self, notebook_data: Dict[str, Any], output_path: str, backup: bool = True) -> str:
        """
        Write notebook to file

        Args:
            notebook_data: Notebook dictionary to write
            output_path: Path to write to
            backup: Whether to backup existing file

        Returns:
            Path to written file
        """
        print(f"Writing notebook to: {output_path}")

        path = Path(output_path)

        path.parent.mkdir(parents=True, exist_ok=True)

        if backup and path.exists():
            backup_path = self._create_backup(path)
            print(f"Backed up existing file to: {backup_path}")

        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(notebook_data, f, indent=2, ensure_ascii=False)

            print("Notebook written successfully")
            return str(path)

        except Exception as e:
            raise RuntimeError(f"Error writing notebook: {e}")

    def _create_backup(self, path: Path) -> str:
        """
        Create backup of existing file

        Args:
            path: Path to backup

        Returns:
            Path to backup file
        """
        stem = path.stem
        suffix = path.suffix
        backup_num = 1

        while True:
            backup_path = path.parent / f"{stem}.backup{backup_num}{suffix}"
            if not backup_path.exists():
                break
            backup_num += 1

        import shutil

        shutil.copy2(path, backup_path)

        return str(backup_path)

    def write_validation_report(self, report: Dict[str, Any], output_path: str) -> str:
        """
        Write validation report to file

        Args:
            report: Validation report dictionary
            output_path: Path to write report

        Returns:
            Path to written report
        """
        print(f"Writing validation report to: {output_path}")

        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)

        try:
            content = self._format_validation_report(report)

            with open(path, "w", encoding="utf-8") as f:
                f.write(content)

            print("Report written successfully")
            return str(path)

        except Exception as e:
            raise RuntimeError(f"Error writing report: {e}")

    def _format_validation_report(self, report: Dict[str, Any]) -> str:
        """Format validation report as text"""
        lines = []
        lines.append("=" * 70)
        lines.append("NBGRADER METADATA VALIDATION REPORT")
        lines.append("=" * 70)
        lines.append("")

        is_valid = report.get("is_valid", False)
        status = "VALID" if is_valid else "INVALID"
        lines.append(f"Status: {status}")
        lines.append("")

        lines.append("Statistics:")
        lines.append(f"  Total Points: {report.get('total_points', 0)}")
        lines.append(f"  Graded Cells: {report.get('graded_cells', 0)}")
        lines.append("")

        issues = report.get("issues", [])
        if issues:
            lines.append(f"Issues Found: {len(issues)}")
            lines.append("")

            errors = [i for i in issues if i.get("severity") == "error"]
            warnings = [i for i in issues if i.get("severity") == "warning"]
            infos = [i for i in issues if i.get("severity") == "info"]

            if errors:
                lines.append(f"ERRORS ({len(errors)}):")
                for err in errors:
                    cell = err.get("cell_index", "N/A")
                    msg = err.get("message", "Unknown error")
                    lines.append(f"  - Cell {cell}: {msg}")
                lines.append("")

            if warnings:
                lines.append(f"WARNINGS ({len(warnings)}):")
                for warn in warnings:
                    cell = warn.get("cell_index", "N/A")
                    msg = warn.get("message", "Unknown warning")
                    lines.append(f"  - Cell {cell}: {msg}")
                lines.append("")

            if infos:
                lines.append(f"INFO ({len(infos)}):")
                for info in infos:
                    cell = info.get("cell_index", "N/A")
                    msg = info.get("message", "Unknown info")
                    lines.append(f"  - Cell {cell}: {msg}")
                lines.append("")
        else:
            lines.append("Issues Found: None")
            lines.append("")

        summary = report.get("summary", "No summary available")
        lines.append("Summary:")
        lines.append(f"  {summary}")
        lines.append("")

        lines.append("=" * 70)

        return "\n".join(lines)

    def write_processing_report(
        self,
        input_path: str,
        output_path: str,
        analysis: List[Dict[str, Any]],
        metadata_plan: List[Dict[str, Any]],
        validation: Dict[str, Any],
        report_path: str,
    ) -> str:
        """
        Write comprehensive processing report

        Args:
            input_path: Input notebook path
            output_path: Output notebook path
            analysis: Analysis results
            metadata_plan: Metadata plan
            validation: Validation report
            report_path: Where to write report

        Returns:
            Path to report
        """
        print(f"Writing processing report to: {report_path}")

        path = Path(report_path)
        path.parent.mkdir(parents=True, exist_ok=True)

        lines = []
        lines.append("=" * 70)
        lines.append("NBGRADER METADATA GENERATION REPORT")
        lines.append("=" * 70)
        lines.append("")

        lines.append("INPUT/OUTPUT:")
        lines.append(f"  Input:  {input_path}")
        lines.append(f"  Output: {output_path}")
        lines.append("")

        lines.append("ANALYSIS:")
        lines.append(f"  Cells Analyzed: {len(analysis)}")
        graded = sum(1 for a in analysis if a.get("grade_type") != "none")
        total_pts = sum(a.get("points", 0) for a in analysis)
        lines.append(f"  Graded Cells: {graded}")
        lines.append(f"  Total Points: {total_pts}")
        lines.append("")

        lines.append("METADATA PLAN:")
        lines.append(f"  Cells in Plan: {len(metadata_plan)}")
        lines.append("")

        lines.append("VALIDATION:")
        is_valid = validation.get("is_valid", False)
        status = "VALID" if is_valid else "INVALID"
        lines.append(f"  Status: {status}")
        lines.append(f"  Total Points: {validation.get('total_points', 0)}")
        lines.append(f"  Graded Cells: {validation.get('graded_cells', 0)}")
        issues_count = len(validation.get("issues", []))
        lines.append(f"  Issues: {issues_count}")
        lines.append("")

        if validation.get("issues"):
            lines.append("VALIDATION ISSUES:")
            for issue in validation["issues"][:10]:
                sev = issue.get("severity", "info")
                cell = issue.get("cell_index", "N/A")
                msg = issue.get("message", "")
                lines.append(f"  [{sev.upper()}] Cell {cell}: {msg}")
            if issues_count > 10:
                lines.append(f"  ... and {issues_count - 10} more")
            lines.append("")

        lines.append("=" * 70)

        content = "\n".join(lines)

        with open(path, "w", encoding="utf-8") as f:
            f.write(content)

        print("Processing report written")
        return str(path)