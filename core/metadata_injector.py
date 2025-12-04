"""
Metadata Injector - Injects NBGrader metadata into notebook cells (FINAL REFINED VERSION)
"""

from typing import Dict, List, Any
from config import Config


class MetadataInjector:
    """Injects NBGrader metadata into notebook cells"""
    
    def __init__(self):
        """Initialize the injector"""
        pass
    
    def inject_metadata(
        self, 
        notebook_data: Dict[str, Any], 
        metadata_plan: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Inject NBGrader metadata into notebook cells
        
        Args:
            notebook_data: Original notebook dictionary
            metadata_plan: List of metadata dictionaries from planner
            
        Returns:
            Modified notebook with injected metadata
        """
        print("💉 Injecting metadata into notebook...")
        
        # Create a deep copy to avoid modifying original
        import copy
        modified_notebook = copy.deepcopy(notebook_data)
        
        cells = modified_notebook.get("cells", [])
        
        # Create index lookup for faster access
        plan_by_index = {
            int(item["cell_index"]): item 
            for item in metadata_plan
        }
        
        injected_count = 0
        
        for idx, cell in enumerate(cells):
            if idx in plan_by_index:
                plan_item = plan_by_index[idx]
                
                # Inject metadata
                self._inject_cell_metadata(cell, plan_item)
                injected_count += 1
        
        print(f"✅ Injected metadata into {injected_count}/{len(cells)} cells")
        
        return modified_notebook
    
    def _inject_cell_metadata(self, cell: Dict[str, Any], plan_item: Dict[str, Any]) -> None:
        """
        Inject metadata into a single cell
        
        Args:
            cell: Cell dictionary to modify
            plan_item: Metadata plan item
        """
        # Ensure metadata dict exists
        if "metadata" not in cell:
            cell["metadata"] = {}
        
        # Get or create nbgrader metadata
        nbgrader_metadata = plan_item.get("nbgrader_metadata", {})
        
        # If no pre-built metadata, construct it
        if not nbgrader_metadata:
            nbgrader_metadata = self._build_nbgrader_metadata(plan_item)
        
        # Inject nbgrader metadata
        cell["metadata"]["nbgrader"] = nbgrader_metadata
        
        # Also set cell_id at top level if needed (some tools expect this)
        cell_id = plan_item.get("cell_id")
        if cell_id:
            cell["metadata"]["nbgrader"]["cell_id"] = cell_id
    
    def _build_nbgrader_metadata(self, plan_item: Dict[str, Any]) -> Dict[str, Any]:
        """
        Build NBGrader metadata dictionary from plan item
        
        Args:
            plan_item: Metadata plan item
            
        Returns:
            NBGrader metadata dictionary
        """
        purpose = plan_item.get("purpose", "student_answer")
        grade_type = plan_item.get("grade_type", "none")
        points = int(plan_item.get("points", 0))
        is_locked = bool(plan_item.get("is_locked", False))
        cell_id = plan_item.get("cell_id", f"cell-{plan_item.get('cell_index', 0)}")
        hidden = plan_item.get("hidden", None)  # ← Get hidden field
        
        # === CORRECTED LOGIC ===
        
        # Determine if cell should be graded (ONLY test cells)
        is_graded = (purpose == "tests")
        
        # Determine solution flag (solution cells AND student_answer cells)
        is_solution = (purpose == "solution" or purpose == "student_answer")
        
        # Determine task flag (for student_answer cells)
        is_task = (purpose == "student_answer")
        
        # Points logic:
        # - Test cells: use points from plan
        # - All other cells: 0 points
        if purpose == "tests":
            final_points = points
        else:
            final_points = 0
        
        # Build base metadata
        metadata = {
            "cell_id": cell_id,
            "locked": is_locked,
            "schema_version": Config.NBGRADER_VERSION,
            "points": final_points,           # ← Only tests have points
            "grade": is_graded,               # ← Only tests are graded
            "solution": is_solution,          # ← Solution + student_answer
            "task": is_task,                  # ← Only student_answer
        }
        
        # Add grade_id for graded cells (test cells)
        if is_graded:
            metadata["grade_id"] = cell_id
        
        # Add hidden field for test cells
        if purpose == "tests" and hidden is not None:
            metadata["hidden"] = bool(hidden)       # ← NEW: Add hidden field for tests
        
        return metadata
    
    def inject_single_cell(
        self, 
        cell: Dict[str, Any], 
        metadata: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Inject metadata into a single cell (utility method)
        
        Args:
            cell: Cell dictionary
            metadata: NBGrader metadata to inject
            
        Returns:
            Modified cell
        """
        if "metadata" not in cell:
            cell["metadata"] = {}
        
        cell["metadata"]["nbgrader"] = metadata
        
        return cell
    
    def remove_metadata(self, notebook_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Remove all NBGrader metadata from notebook (utility)
        
        Args:
            notebook_data: Notebook dictionary
            
        Returns:
            Notebook with metadata removed
        """
        print("🗑️ Removing existing metadata...")
        
        import copy
        cleaned_notebook = copy.deepcopy(notebook_data)
        
        cells = cleaned_notebook.get("cells", [])
        removed_count = 0
        
        for cell in cells:
            metadata = cell.get("metadata", {})
            if "nbgrader" in metadata:
                del metadata["nbgrader"]
                removed_count += 1
        
        print(f"✅ Removed metadata from {removed_count} cells")
        
        return cleaned_notebook
    
    def update_metadata(
        self, 
        notebook_data: Dict[str, Any], 
        cell_index: int, 
        updates: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Update metadata for a specific cell
        
        Args:
            notebook_data: Notebook dictionary
            cell_index: Index of cell to update
            updates: Dictionary of fields to update
            
        Returns:
            Modified notebook
        """
        cells = notebook_data.get("cells", [])
        
        if cell_index < 0 or cell_index >= len(cells):
            raise IndexError(f"Cell index {cell_index} out of range")
        
        cell = cells[cell_index]
        
        if "metadata" not in cell:
            cell["metadata"] = {}
        if "nbgrader" not in cell["metadata"]:
            cell["metadata"]["nbgrader"] = {}
        
        # Update fields
        cell["metadata"]["nbgrader"].update(updates)
        
        return notebook_data