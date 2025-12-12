import json
import hashlib
from typing import Dict, List, Any, Optional
from groq import Groq

from config import Config
from utils.prompts import METADATA_PLANNER_SYSTEM_PROMPT, METADATA_PLANNER_USER_PROMPT


class MetadataPlanner:
    """Converts analyzer output to injection-ready metadata using Groq (with deterministic fallbacks)"""

    def __init__(self, client: Optional[Groq] = None):
        Config.validate()
        self.client = client if client is not None else Groq(api_key=Config.GROQ_API_KEY)
        self.model = Config.GROQ_MODEL_NAME
        self.max_tokens = Config.MAX_TOKENS
        self.temperature = Config.TEMPERATURE

    def plan_metadata(
        self, notebook_data: Dict[str, Any], analysis_results: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        Primary entrypoint.

        Args:
            notebook_data: Parsed notebook dictionary (from NotebookParser)
            analysis_results: List of dicts returned by AnalyzerAgent (one per cell)

        Returns:
            List of metadata dicts ready for injection
        """
        # Ask LLM to produce a refined plan
        print(analysis_results)
        try:
            llm_plan = self._ask_llm_for_plan(notebook_data, analysis_results)
            validated_plan = self._normalize_and_validate_plan(llm_plan, notebook_data, analysis_results)
            return validated_plan
        except Exception as e:
            print(f"❌ LLM planning failed: {e}. Falling back to deterministic planner.")
            # Deterministic fallback
            return self._deterministic_plan(notebook_data, analysis_results)

    def _ask_llm_for_plan(self, notebook_data: Dict[str, Any], analysis_results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Ask the Groq LLM to convert analyzer output into a metadata plan."""
        analysis_json = json.dumps(analysis_results, ensure_ascii=False, indent=2)
        nb_summary = {
            "total_cells": len(notebook_data.get("cells", []))
        }
        user_prompt = METADATA_PLANNER_USER_PROMPT.format(
            notebook_summary=json.dumps(nb_summary),
            analysis_results=analysis_json
        )

        messages = [
            {"role": "system", "content": METADATA_PLANNER_SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ]

        response = self.client.chat.completions.create(
            model=self.model,
            max_tokens=self.max_tokens,
            temperature=self.temperature,
            messages=messages,
        )

        try:
            response_text = response.choices[0].message.content
        except Exception:
            response_text = getattr(response, "text", "") or str(response)

        # Clean and parse JSON
        cleaned = response_text.strip()
        if cleaned.startswith("```json"):
            cleaned = cleaned[len("```json"):].strip()
        if cleaned.startswith("```"):
            cleaned = cleaned[3:].strip()
        if cleaned.endswith("```"):
            cleaned = cleaned[:-3].strip()

        try:
            parsed = json.loads(cleaned)
        except json.JSONDecodeError:
            start = cleaned.find("[")
            end = cleaned.rfind("]") + 1
            if start != -1 and end != -1 and end > start:
                parsed = json.loads(cleaned[start:end])
            else:
                raise json.JSONDecodeError("No JSON array found in planner LLM response", cleaned, 0)

        if not isinstance(parsed, list):
            raise ValueError("Planner LLM must return a JSON array of metadata objects.")

        return parsed

    def _normalize_and_validate_plan(
        self, llm_plan: List[Dict[str, Any]], notebook_data: Dict[str, Any], analysis_results: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Ensure each plan item has required fields and consistent values."""
        cells = notebook_data.get("cells", [])
        normalized = []

        # Build quick lookup of analyzer by index
        analyzer_by_index = {int(item["cell_index"]): item for item in analysis_results if "cell_index" in item}

        for idx, item in enumerate(llm_plan):
            try:
                if "cell_index" not in item:
                    raise ValueError(f"Planner item missing 'cell_index': {item}")

                cell_index = int(item["cell_index"])
                source = ""
                if 0 <= cell_index < len(cells):
                    source = "".join(cells[cell_index].get("source", []))

                # Pull defaults from analyzer if field missing
                analyzer_item = analyzer_by_index.get(cell_index, {})

                cell_type = item.get("cell_type") or analyzer_item.get("cell_type") or "code"
                purpose = item.get("purpose") or analyzer_item.get("purpose") or "student_answer"
                grade_type = item.get("grade_type") or analyzer_item.get("grade_type") or "none"
                points = item.get("points")
                is_locked = item.get("is_locked")
                cell_id = item.get("cell_id")

                # Normalize types
                try:
                    points = int(points) if points is not None else None
                except Exception:
                    points = None

                if is_locked is None:
                    is_locked = bool(analyzer_item.get("is_locked", False))

                # Fill missing points using heuristics
                if points is None:
                    points = self._heuristic_points(all_fields={"cell_type": cell_type, "purpose": purpose, "source": source})

                # Fill missing cell_id deterministically
                if not cell_id:
                    cell_id = self._generate_cell_id(cell_index, source)

                # 🆕 Get hidden value from analyzer (for test cells)
                hidden_value = item.get("hidden")
                if hidden_value is None:
                    hidden_value = analyzer_item.get("hidden", None)

                # Compose nbgrader metadata
                nbgrader_md = {
                    "schema_version": Config.NBGRADER_VERSION,
                    "locked": bool(is_locked),
                    "points": int(points),
                    "grade": grade_type in ("autograded", "manual"),
                    "cell_type": cell_type,
                }

                # 🆕 Add hidden field for test cells
                if purpose == "tests" and hidden_value is not None:
                    nbgrader_md["hidden"] = bool(hidden_value)

                normalized_item = {
                    "cell_index": cell_index,
                    "cell_type": cell_type,
                    "purpose": purpose,
                    "grade_type": grade_type,
                    "points": int(points),
                    "is_locked": bool(is_locked),
                    "cell_id": cell_id,
                    "hidden": hidden_value,  # 🆕 Include in normalized item
                    "nbgrader_metadata": nbgrader_md,
                }

                normalized.append(normalized_item)
            except Exception as e:
                print(f"⚠️ Skipping invalid planner item at position {idx}: {e}")

        # Sanity check: ensure every analyzer cell has a plan
        analyzer_indices = {int(item["cell_index"]) for item in analysis_results if "cell_index" in item}
        planned_indices = {p["cell_index"] for p in normalized}
        missing = analyzer_indices - planned_indices
        if missing:
            print(f"⚠️ Planner missed indices {sorted(list(missing))}. Adding deterministic entries.")
            for ci in sorted(missing):
                analyzer_item = analyzer_by_index.get(ci, {})
                source = ""
                if 0 <= ci < len(cells):
                    source = "".join(cells[ci].get("source", []))
                
                hidden_val = analyzer_item.get("hidden", None)
                
                normalized.append(
                    {
                        "cell_index": ci,
                        "cell_type": analyzer_item.get("cell_type", "code"),
                        "purpose": analyzer_item.get("purpose", "student_answer"),
                        "grade_type": analyzer_item.get("grade_type", "none"),
                        "points": self._heuristic_points(all_fields={"cell_type": analyzer_item.get("cell_type", "code"), "purpose": analyzer_item.get("purpose", "student_answer"), "source": source}),
                        "is_locked": bool(analyzer_item.get("is_locked", False)),
                        "cell_id": self._generate_cell_id(ci, source),
                        "hidden": hidden_val,
                        "nbgrader_metadata": {},
                    }
                )

        normalized_sorted = sorted(normalized, key=lambda x: int(x["cell_index"]))
        return normalized_sorted

    def _heuristic_points(self, all_fields: Dict[str, Any]) -> int:
        """Simple heuristic for assigning points when LLM doesn't provide them."""
        purpose = all_fields.get("purpose", "").lower()
        cell_type = all_fields.get("cell_type", "").lower()
        source = all_fields.get("source", "") or ""

        # ONLY test cells should have points
        if purpose == "tests":
            length = len(source)
            if length < 100:
                return 1
            elif length < 400:
                return 2
            else:
                return 3
        
        # All other cells: 0 points
        return 0

    def _generate_cell_id(self, cell_index: int, source: str) -> str:
        """Deterministic cell id generator."""
        digest = hashlib.sha1(source.encode("utf-8")).hexdigest()[:8]
        return f"cell-{cell_index}-{digest}"

    def _deterministic_plan(self, notebook_data: Dict[str, Any], analysis_results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Deterministic fallback."""
        cells = notebook_data.get("cells", [])
        plan = []
        for item in analysis_results:
            ci = int(item.get("cell_index", -1))
            source = ""
            if 0 <= ci < len(cells):
                source = "".join(cells[ci].get("source", []))

            cell_type = item.get("cell_type", "code")
            purpose = item.get("purpose", "student_answer")
            grade_type = item.get("grade_type", "none")
            points = item.get("points")
            if points is None:
                points = self._heuristic_points({"cell_type": cell_type, "purpose": purpose, "source": source})
            is_locked = bool(item.get("is_locked", False))
            cell_id = self._generate_cell_id(ci, source)
            hidden_val = item.get("hidden", None)

            nbgrader_md = {
                "schema_version": Config.NBGRADER_VERSION,
                "locked": is_locked,
                "points": int(points),
                "grade": grade_type in ("autograded", "manual"),
                "cell_type": cell_type,
            }
            
            if purpose == "tests" and hidden_val is not None:
                nbgrader_md["hidden"] = bool(hidden_val)

            plan.append(
                {
                    "cell_index": ci,
                    "cell_type": cell_type,
                    "purpose": purpose,
                    "grade_type": grade_type,
                    "points": int(points),
                    "is_locked": is_locked,
                    "cell_id": cell_id,
                    "hidden": hidden_val,
                    "nbgrader_metadata": nbgrader_md,
                }
            )
        return sorted(plan, key=lambda x: int(x["cell_index"]))