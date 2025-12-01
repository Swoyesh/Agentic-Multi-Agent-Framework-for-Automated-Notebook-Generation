import nbformat
from typing import List, Dict


def load_notebook(path: str) -> nbformat.NotebookNode:
    with open(path, "r", encoding="UTF-8") as f:
        return nbformat.read(f, as_version=4)


def save_notebook(nb: nbformat.NotebookNode, path: str):
    with open(path, "w", encoding="UTF-8") as f:
        nbformat.write(nb, f)


def extract_code_cells(nb: nbformat.NotebookNode) -> List[Dict]:
    code_cells = []

    for idx, cell in enumerate(nb.cells):
        if cell.cell_type == "code":
            code_cells.append(
                {
                    "index": idx,
                    "source": cell.source,
                    "has_solution_marker": "### BEGIN SOLUTION" in cell.source,
                }
            )

    return code_cells


def notebook_to_text(nb: nbformat.NotebookNode) -> str:
    text = []

    for idx, cell in enumerate(nb.cells):
        if cell.cell_type == "markdown":
            text.append(f"[MARKDOWN CELL {idx}]")
            text.append(cell.source)
            text.append("")

        elif cell.cell_type == "code":
            text.append(f"[CODE CELL {idx}]")
            text.append(cell.source)
            text.append("")

    return "\n".join(text)


def count_cells(nb: nbformat.NotebookNode) -> Dict:
    count_dict = {"code": 0, "markdown": 0, "total": len(nb.cells)}

    for cell in nb.cells:
        if cell.cell_type == "markdown":
            count_dict["markdown"] += 1

        elif cell.cell_type == "code":
            count_dict["code"] += 1

    return count_dict