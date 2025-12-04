import json
from typing import Dict, List, Any
from groq import Groq
from config import Config
from utils.prompts import ANALYZER_SYSTEM_PROMPT, ANALYZER_USER_PROMPT


class AnalyzerAgent:
    """LLM-based agent to analyze notebook cells using Groq API"""
    
    def __init__(self):
        """Initialize the analyzer agent"""
        Config.validate()
        self.client = Groq(api_key=Config.GROQ_API_KEY)
        self.model = Config.GROQ_MODEL_NAME
        self.max_tokens = Config.MAX_TOKENS
        self.temperature = Config.TEMPERATURE
    
    def analyze_notebook(self, notebook_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Analyze notebook cells using Groq LLM"""
        
        print("🔍 Analyzing notebook with LLM (Groq)...")
        
        # Prepare content
        notebook_content = self._prepare_notebook_content(notebook_data)

        # Create prompt
        user_prompt = ANALYZER_USER_PROMPT.format(
            notebook_content=notebook_content
        )

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                max_tokens=self.max_tokens,
                temperature=self.temperature,
                messages=[
                    {"role": "system", "content": ANALYZER_SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt}
                ]
            )

            response_text = response.choices[0].message.content
            print(f"📝 LLM Response received (length: {len(response_text)} chars)")

            analysis_results = self._parse_llm_response(response_text)

            print(f"✅ Analysis complete: {len(analysis_results)} cells analyzed")
            return analysis_results

        except Exception as e:
            print(f"❌ Groq API Error: {e}")
            raise

    def _prepare_notebook_content(self, notebook_data: Dict[str, Any]) -> str:
        """Format notebook content for LLM analysis"""
        
        cells = notebook_data.get("cells", [])
        content_parts = []

        for idx, cell in enumerate(cells):
            cell_type = cell.get("cell_type", "unknown")
            source = "".join(cell.get("source", []))

            content_parts.append(f"--- CELL {idx} ({cell_type.upper()}) ---")
            content_parts.append(source)
            content_parts.append("")

        return "\n".join(content_parts)

    def _parse_llm_response(self, response_text: str) -> List[Dict[str, Any]]:
        """Parse Groq LLM JSON response safely"""
        
        cleaned = response_text.strip()

        # Remove code fences if present
        if cleaned.startswith("```json"):
            cleaned = cleaned[7:]
        if cleaned.startswith("```"):
            cleaned = cleaned[3:]
        if cleaned.endswith("```"):
            cleaned = cleaned[:-3]

        cleaned = cleaned.strip()

        try:
            parsed = json.loads(cleaned)

            if not isinstance(parsed, list):
                raise ValueError("Expected JSON array.")

            # Updated required fields to include 'hidden'
            required_fields = [
                "cell_index",
                "cell_type",
                "purpose",
                "grade_type",
                "points",
                "is_locked",
                "hidden",        # ← ADDED: hidden field is now required
            ]

            for item in parsed:
                for field in required_fields:
                    if field not in item:
                        raise ValueError(f"Missing required field: {field}")
                
                # Validate hidden field values
                hidden_value = item.get("hidden")
                if hidden_value is not None and not isinstance(hidden_value, bool):
                    # Convert to bool or null if it's a string
                    if isinstance(hidden_value, str):
                        if hidden_value.lower() == "true":
                            item["hidden"] = True
                        elif hidden_value.lower() == "false":
                            item["hidden"] = False
                        elif hidden_value.lower() in ["null", "none"]:
                            item["hidden"] = None
                        else:
                            raise ValueError(f"Invalid hidden value: {hidden_value}")

            return parsed

        except json.JSONDecodeError:
            print("❌ JSON parse failed. Cleaned response preview:")
            print(cleaned[:500] + "...")
            raise

    def analyze_single_cell(self, cell: Dict[str, Any], context: str = "") -> Dict[str, Any]:
        """Analyze a single notebook cell"""

        cell_type = cell.get("cell_type", "code")
        source = "".join(cell.get("source", []))

        prompt = f"""
Analyze this single cell:

CELL TYPE: {cell_type}
CONTENT:
{source}

CONTEXT:
{context}

Respond in JSON:
{{
  "purpose": "solution/tests/readonly/description/student_answer",
  "grade_type": "autograded/manual/none",
  "points": <number>,
  "is_locked": true/false,
  "hidden": true/false/null,
  "cell_id": "suggested_id" or null,
  "reasoning": "explanation"
}}

Remember:
- Points ONLY for test cells
- hidden=true/false for test cells, null for others
"""

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                max_tokens=1000,
                temperature=self.temperature,
                messages=[
                    {"role": "system", "content": ANALYZER_SYSTEM_PROMPT},
                    {"role": "user", "content": prompt},
                ],
            )

            response_text = response.choices[0].message.content
            result = self._parse_llm_response(response_text)
            return result

        except Exception as e:
            print(f"⚠️ Single cell analysis failed: {e}")
            return {
                "purpose": "student_answer",
                "grade_type": "none",
                "points": 0,
                "is_locked": False,
                "hidden": None,
                "cell_id": None,
                "reasoning": "Default analysis due to LLM error",
            }