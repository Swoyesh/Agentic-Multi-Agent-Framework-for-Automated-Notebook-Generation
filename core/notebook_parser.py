import json
from pathlib import Path


class NotebookParser:
    """Parser for Jupyter notebooks"""

    def __init__(self):
        """Initialize the parser"""
        pass

    def parse(self, notebook_path):
        """
        Parse a Jupyter notebook file

        Args:
            notebook_path: Path to .ipynb file

        Returns:
            Parsed notebook dictionary
        """
        print(f"📖 Parsing notebook: {notebook_path}")

        path = Path(notebook_path)

        if not path.exists():
            raise FileNotFoundError(f"Notebook not found: {notebook_path}")

        if not path.suffix == ".ipynb":
            raise ValueError(f"Not a notebook file: {notebook_path}")

        try:
            with open(path, "r", encoding="utf-8") as f:
                notebook_data = json.load(f)

            self._validate_notebook_structure(notebook_data)

            cells_count = len(notebook_data.get("cells", []))
            print(f"Notebook parsed successfully: {cells_count} cells")

            return notebook_data

        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON in notebook: {e}")
        except Exception as e:
            raise RuntimeError(f"Error parsing notebook: {e}")

    def _validate_notebook_structure(self, notebook_data):
        """
        Validate basic notebook structure

        Args:
            notebook_data: Parsed notebook dictionary

        Raises:
            ValueError: If structure is invalid
        """
        if not isinstance(notebook_data, dict):
            raise ValueError("Notebook must be a dictionary")

        if "cells" not in notebook_data:
            raise ValueError("Notebook missing 'cells' key")

        if not isinstance(notebook_data["cells"], list):
            raise ValueError("'cells' must be a list")

        for idx, cell in enumerate(notebook_data["cells"]):
            if not isinstance(cell, dict):
                raise ValueError(f"Cell {idx} is not a dictionary")

            if "cell_type" not in cell:
                raise ValueError(f"Cell {idx} missing 'cell_type'")

            if cell["cell_type"] not in ["code", "markdown", "raw"]:
                raise ValueError(f"Cell {idx} has invalid cell_type: {cell['cell_type']}")

    def get_cell_summary(self, notebook_data):
        """
        Get summary information about notebook cells

        Args:
            notebook_data: Parsed notebook dictionary

        Returns:
            Summary dictionary
        """
        cells = notebook_data.get("cells", [])

        summary = {
            "total_cells": len(cells),
            "code_cells": 0,
            "markdown_cells": 0,
            "raw_cells": 0,
            "cells_with_nbgrader_metadata": 0,
            "graded_cells": 0,
        }

        for cell in cells:
            cell_type = cell.get("cell_type")

            if cell_type == "code":
                summary["code_cells"] += 1
            elif cell_type == "markdown":
                summary["markdown_cells"] += 1
            elif cell_type == "raw":
                summary["raw_cells"] += 1

            metadata = cell.get("metadata", {})
            if "nbgrader" in metadata:
                summary["cells_with_nbgrader_metadata"] += 1

                if metadata["nbgrader"].get("grade"):
                    summary["graded_cells"] += 1

        return summary

    def extract_markdown_descriptions(self, notebook_data):
        """
        Extract markdown cell contents

        Args:
            notebook_data: Parsed notebook dictionary

        Returns:
            Dictionary mapping cell index to markdown content
        """
        cells = notebook_data.get("cells", [])
        markdown_cells = {}

        for idx, cell in enumerate(cells):
            if cell.get("cell_type") == "markdown":
                source = "".join(cell.get("source", []))
                markdown_cells[idx] = source

        return markdown_cells

    def extract_code_cells(self, notebook_data):
        """
        Extract code cell contents

        Args:
            notebook_data: Parsed notebook dictionary

        Returns:
            Dictionary mapping cell index to code content
        """
        cells = notebook_data.get("cells", [])
        code_cells = {}

        for idx, cell in enumerate(cells):
            if cell.get("cell_type") == "code":
                source = "".join(cell.get("source", []))
                code_cells[idx] = source

        return code_cells