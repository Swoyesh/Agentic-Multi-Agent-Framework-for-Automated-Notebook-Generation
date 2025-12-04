import json
from typing import Dict, List, Any, Optional
from groq import Groq
from config import Config
from utils.prompts import VALIDATOR_SYSTEM_PROMPT, VALIDATOR_USER_PROMPT


class ValidatorAgent:
    """LLM-based validator for NBGrader metadata"""

    def __init__(self, client: Optional[Groq] = None):
        """Initialize the validator agent"""
        Config.validate()
        self.client = client if client is not None else Groq(api_key=Config.GROQ_API_KEY)
        self.model = Config.GROQ_MODEL_NAME
        self.max_tokens = Config.MAX_TOKENS
        self.temperature = Config.TEMPERATURE

    def validate_notebook(self, notebook_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Validate NBGrader metadata in a notebook using LLM

        Args:
            notebook_data: Complete notebook dictionary with metadata

        Returns:
            Validation report dictionary
        """
        print("Validating notebook with LLM (Groq)...")

        notebook_json = json.dumps(notebook_data, indent=2, ensure_ascii=False)

        if len(notebook_json) > 15000:
            print("Notebook too large, truncating for validation...")
            notebook_json = notebook_json[:15000] + "\n... (truncated)"

        user_prompt = VALIDATOR_USER_PROMPT.format(notebook_json=notebook_json)

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                max_tokens=self.max_tokens,
                temperature=self.temperature,
                messages=[
                    {"role": "system", "content": VALIDATOR_SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt},
                ],
            )

            response_text = response.choices[0].message.content
            print("Validation response received")

            validation_report = self._parse_validation_response(response_text)

            self._print_validation_summary(validation_report)

            return validation_report

        except Exception as e:
            print(f"Groq API Error during validation: {e}")
            return self._quick_validation(notebook_data)

    def _parse_validation_response(self, response_text: str) -> Dict[str, Any]:
        """Parse LLM validation response"""
        cleaned = response_text.strip()

        if cleaned.startswith("```json"):
            cleaned = cleaned[7:]
        if cleaned.startswith("```"):
            cleaned = cleaned[3:]
        if cleaned.endswith("```"):
            cleaned = cleaned[:-3]

        cleaned = cleaned.strip()

        try:
            parsed = json.loads(cleaned)

            required = ["is_valid", "total_points", "graded_cells", "issues"]
            for field in required:
                if field not in parsed:
                    print(f"Missing field '{field}' in validation response")
                    parsed[field] = None if field in ["total_points", "graded_cells"] else []

            return parsed

        except json.JSONDecodeError as e:
            print(f"Failed to parse validation JSON: {e}")
            print(f"Response preview: {cleaned[:500]}")
            return {
                "is_valid": False,
                "total_points": 0,
                "graded_cells": 0,
                "issues": [
                    {
                        "severity": "error",
                        "cell_index": None,
                        "message": f"Failed to parse validation response: {e}",
                    }
                ],
                "summary": "Validation failed due to parsing error",
            }

    def _print_validation_summary(self, report: Dict[str, Any]) -> None:
        """Print validation summary"""
        is_valid = report.get("is_valid", False)
        total_points = report.get("total_points", 0)
        graded_cells = report.get("graded_cells", 0)
        issues = report.get("issues", [])

        status_icon = "Done" if is_valid else "Error"
        print(f"\n{status_icon} Validation Result: {'VALID' if is_valid else 'INVALID'}")
        print(f"   Total Points: {total_points}")
        print(f"   Graded Cells: {graded_cells}")
        print(f"   Issues Found: {len(issues)}")

        if issues:
            errors = [i for i in issues if i.get("severity") == "error"]
            warnings = [i for i in issues if i.get("severity") == "warning"]

            if errors:
                print(f"   Errors: {len(errors)}")
                for err in errors[:3]:
                    cell = err.get("cell_index")
                    msg = err.get("message", "Unknown error")
                    print(f"      - Cell {cell}: {msg}")

            if warnings:
                print(f"   Warnings: {len(warnings)}")

    def _quick_validation(self, notebook_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Quick deterministic validation (fallback)

        Args:
            notebook_data: Notebook dictionary

        Returns:
            Basic validation report
        """
        print("⚡ Running quick validation (deterministic fallback)...")

        cells = notebook_data.get("cells", [])
        total_points = 0
        graded_cells = 0
        issues = []

        cell_ids = set()

        for idx, cell in enumerate(cells):
            metadata = cell.get("metadata", {})
            nbgrader = metadata.get("nbgrader", {})

            if not nbgrader:
                issues.append(
                    {
                        "severity": "warning",
                        "cell_index": idx,
                        "message": "Cell missing nbgrader metadata",
                    }
                )
                continue

            cell_id = nbgrader.get("cell_id")
            if not cell_id:
                issues.append(
                    {"severity": "error", "cell_index": idx, "message": "Missing cell_id"}
                )
            elif cell_id in cell_ids:
                issues.append(
                    {
                        "severity": "error",
                        "cell_index": idx,
                        "message": f"Duplicate cell_id: {cell_id}",
                    }
                )
            else:
                cell_ids.add(cell_id)

            is_graded = nbgrader.get("grade", False)
            points = nbgrader.get("points", 0)

            if is_graded:
                graded_cells += 1
                total_points += points

                if points <= 0:
                    issues.append(
                        {
                            "severity": "error",
                            "cell_index": idx,
                            "message": "Graded cell must have points > 0",
                        }
                    )

        is_valid = len([i for i in issues if i.get("severity") == "error"]) == 0

        return {
            "is_valid": is_valid,
            "total_points": total_points,
            "graded_cells": graded_cells,
            "issues": issues,
            "summary": f"Quick validation: {len(issues)} issues found",
        }

    def validate_metadata_plan(self, metadata_plan: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Validate a metadata plan before injection

        Args:
            metadata_plan: List of metadata dictionaries

        Returns:
            Validation report
        """
        print("Validating metadata plan...")

        issues = []
        cell_ids = set()
        total_points = 0
        graded_cells = 0

        for item in metadata_plan:
            cell_index = item.get("cell_index")
            cell_id = item.get("cell_id")
            points = item.get("points", 0)
            grade_type = item.get("grade_type", "none")

            if cell_id:
                if cell_id in cell_ids:
                    issues.append(
                        {
                            "severity": "error",
                            "cell_index": cell_index,
                            "message": f"Duplicate cell_id in plan: {cell_id}",
                        }
                    )
                cell_ids.add(cell_id)

            if grade_type in ["autograded", "manual"]:
                graded_cells += 1
                total_points += points

                if points <= 0:
                    issues.append(
                        {
                            "severity": "warning",
                            "cell_index": cell_index,
                            "message": "Graded cell should have points > 0",
                        }
                    )

        is_valid = len([i for i in issues if i.get("severity") == "error"]) == 0

        report = {
            "is_valid": is_valid,
            "total_points": total_points,
            "graded_cells": graded_cells,
            "issues": issues,
            "summary": f"Plan validation: {len(cell_ids)} cells, {total_points} points",
        }

        self._print_validation_summary(report)
        return report