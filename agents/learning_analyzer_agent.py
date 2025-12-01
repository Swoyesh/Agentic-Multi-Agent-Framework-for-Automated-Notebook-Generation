"""
Learning Analyzer Agent - Improved Version
Analyzes educational notebooks to extract topics, concepts, learning objectives, and difficulty level.
"""

import json
from typing import Dict, List, Any, Optional
from groq import Groq

from config import Config
from core.notebook_parser import NotebookParser
from utils.prompts import LEARNING_ANALYZER_SYSTEM_PROMPT, LEARNING_ANALYZER_USER_PROMPT


class LearningAnalyzerAgent:
    """
    Analyzes learning notebooks to extract educational content map
    
    Uses LLM to understand:
    - What topics are being taught
    - Key concepts and ideas
    - Learning objectives
    - Difficulty level
    - Important examples
    """
    
    def __init__(self, api_key: Optional[str] = None):
        """
        Initialize the Learning Analyzer Agent
        
        Args:
            api_key: Optional Groq API key (uses Config if not provided)
        """
        Config.validate()
        
        self.client = Groq(api_key=api_key or Config.GROQ_API_KEY)
        self.model = Config.GROQ_MODEL_NAME
        self.max_tokens = Config.MAX_TOKENS
        self.temperature = Config.TEMPERATURE
        
        self.parser = NotebookParser()
        self.debug = Config.DEBUG
        
        self._log("LearningAnalyzerAgent initialized")
        self._log(f"   Model: {self.model}")
    
    def analyze(self, notebook_path: str) -> Dict[str, Any]:
        """
        Analyze a learning notebook and extract educational content map
        
        Args:
            notebook_path: Path to the .ipynb file
            
        Returns:
            Dictionary containing:
                - topics: List of main topics covered
                - concepts: List of key concepts/ideas
                - learning_objectives: List of learning goals
                - difficulty_level: Overall difficulty (beginner/intermediate/advanced)
                - examples: List of key code examples with descriptions
                - key_points: Important takeaways
                - estimated_duration: Time to learn content
        """
        self._log("\n" + "=" * 70)
        self._log("ANALYZING LEARNING CONTENT")
        self._log("=" * 70)
        self._log(f"   Notebook: {notebook_path}")
        
        # Parse notebook
        self._log("\n   Step 1: Reading notebook...")
        notebook_data = self.parser.parse(notebook_path)
        
        # Extract content
        self._log("   Step 2: Extracting content...")
        notebook_content = self._extract_content(notebook_data)
        self._log(f"      Content length: {len(notebook_content)} characters")
        
        # Build prompt
        user_prompt = LEARNING_ANALYZER_USER_PROMPT.format(
            notebook_content=notebook_content[:15000]  
        )
        
        # Call LLM
        self._log("   Step 3: Analyzing with LLM...")
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": LEARNING_ANALYZER_SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=self.temperature,
                max_tokens=self.max_tokens
            )
            
            response_text = response.choices[0].message.content.strip()
            self._log(f"      LLM response received ({len(response_text)} chars)")
            
            # Parse response
            self._log("   Step 4: Parsing response...")
            content_map = self._parse_response(response_text)
            
            # Validate
            self._log("   Step 5: Validating content map...")
            content_map = self._validate_content_map(content_map)
            
            self._log("\n" + "=" * 70)
            self._log("ANALYSIS COMPLETE")
            self._log(f"   Topics: {len(content_map['topics'])}")
            self._log(f"   Concepts: {len(content_map['concepts'])}")
            self._log(f"   Learning objectives: {len(content_map['learning_objectives'])}")
            self._log(f"   Difficulty: {content_map['difficulty_level']}")
            self._log("=" * 70)
            
            return content_map
            
        except Exception as e:
            self._log(f"\n   Error during analysis: {e}")
            raise
    
    def _extract_content(self, notebook_data: Dict[str, Any]) -> str:
        """
        Extract content from parsed notebook
        
        Args:
            notebook_data: Parsed notebook dictionary
            
        Returns:
            Formatted string of notebook content
        """
        cells = notebook_data.get("cells", [])
        content_parts = []
        
        for idx, cell in enumerate(cells):
            cell_type = cell.get("cell_type", "")
            source = self._get_cell_source(cell)
            
            if not source.strip():
                continue
            
            if cell_type == "markdown":
                content_parts.append(f"[MARKDOWN - Cell {idx}]\n{source}\n")
            elif cell_type == "code":
                content_parts.append(f"[CODE - Cell {idx}]\n{source}\n")
        
        return "\n".join(content_parts)
    
    def _parse_response(self, response_text: str) -> Dict[str, Any]:
        """
        Parse LLM response into content map
        
        Args:
            response_text: Raw LLM response
            
        Returns:
            Parsed content map dictionary
        """
        # Clean response
        cleaned = response_text.strip()
        
        # Remove markdown code blocks
        if cleaned.startswith("```json"):
            cleaned = cleaned[7:]
        elif cleaned.startswith("```"):
            cleaned = cleaned[3:]
        
        if cleaned.endswith("```"):
            cleaned = cleaned[:-3]
        
        cleaned = cleaned.strip()
        
        # Extract JSON
        start = cleaned.find("{")
        end = cleaned.rfind("}") + 1
        
        if start != -1 and end > start:
            cleaned = cleaned[start:end]
        
        try:
            content_map = json.loads(cleaned)
            return content_map
            
        except json.JSONDecodeError as e:
            self._log(f"      JSON parse error: {e}")
            self._log(f"      Response preview: {cleaned[:200]}...")
            
            # Return default structure
            return self._get_default_content_map()
    
    def _validate_content_map(self, content_map: Dict[str, Any]) -> Dict[str, Any]:
        """
        Validate and normalize content map structure
        
        Args:
            content_map: Raw content map from LLM
            
        Returns:
            Validated and normalized content map
        """
        # Required keys with defaults
        required = {
            "topics": [],
            "concepts": [],
            "learning_objectives": [],
            "difficulty_level": "intermediate",
            "examples": [],
            "key_points": [],
            "estimated_duration": "unknown"
        }
        
        # Ensure all required keys exist
        for key, default in required.items():
            if key not in content_map:
                content_map[key] = default
        
        # Validate types
        for key in ["topics", "concepts", "learning_objectives", "examples", "key_points"]:
            if not isinstance(content_map[key], list):
                content_map[key] = []
        
        # Validate difficulty level
        valid_difficulties = ["beginner", "intermediate", "advanced"]
        if content_map["difficulty_level"] not in valid_difficulties:
            content_map["difficulty_level"] = "intermediate"
        
        # Ensure at least some content
        if len(content_map["topics"]) == 0:
            self._log("      No topics found, using default")
            content_map["topics"] = ["Programming Concepts"]
        
        if len(content_map["learning_objectives"]) == 0:
            self._log("      No learning objectives found, using default")
            content_map["learning_objectives"] = ["Students will understand the covered topics"]
        
        return content_map
    
    def _get_default_content_map(self) -> Dict[str, Any]:
        """Get default content map structure"""
        return {
            "topics": ["Programming Concepts"],
            "concepts": [],
            "learning_objectives": ["Students will understand the covered topics"],
            "difficulty_level": "intermediate",
            "examples": [],
            "key_points": [],
            "estimated_duration": "unknown"
        }
    
    def _get_cell_source(self, cell: Dict[str, Any]) -> str:
        """Get cell source as string"""
        source = cell.get("source", "")
        if isinstance(source, list):
            return "".join(source)
        return str(source)
    
    def print_content_map(self, content_map: Dict[str, Any]):
        """
        Pretty print the content map
        
        Args:
            content_map: The content map dictionary to print
        """
        print("\n" + "=" * 70)
        print("LEARNING CONTENT ANALYSIS")
        print("=" * 70)
        
        print(f"\nDIFFICULTY LEVEL: {content_map['difficulty_level'].upper()}")
        print(f"⏱️  ESTIMATED DURATION: {content_map.get('estimated_duration', 'unknown')}")
        
        print("\nTOPICS:")
        for topic in content_map['topics']:
            print(f"  • {topic}")
        
        print("\nKEY CONCEPTS:")
        for concept in content_map['concepts']:
            print(f"  • {concept}")
        
        print("\nLEARNING OBJECTIVES:")
        for obj in content_map['learning_objectives']:
            print(f"  • {obj}")
        
        if content_map.get('key_points'):
            print("\nKEY POINTS:")
            for point in content_map['key_points']:
                print(f"  • {point}")
        
        if content_map.get('examples'):
            print("\nKEY EXAMPLES:")
            for i, example in enumerate(content_map['examples'][:3], 1):  # Show first 3
                desc = example.get('description', 'No description')
                concept = example.get('concept', 'N/A')
                print(f"  {i}. {desc} (illustrates: {concept})")
        
        print("\n" + "=" * 70)
    
    def save_content_map(self, content_map: Dict[str, Any], output_path: str):
        """
        Save content map to JSON file
        
        Args:
            content_map: Content map to save
            output_path: Output file path
        """
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(content_map, f, indent=2, ensure_ascii=False)
        
        self._log(f"   Content map saved: {output_path}")
    
    def load_content_map(self, input_path: str) -> Dict[str, Any]:
        """
        Load content map from JSON file
        
        Args:
            input_path: Input file path
            
        Returns:
            Loaded content map
        """
        with open(input_path, 'r', encoding='utf-8') as f:
            content_map = json.load(f)
        
        self._log(f"   Content map loaded: {input_path}")
        return content_map
    
    def _log(self, msg: str):
        """Log message if debug enabled"""
        if self.debug:
            print(msg)


# ============================================================================
# STANDALONE TESTING
# ============================================================================

if __name__ == "__main__":
    import sys
    
    if len(sys.argv) < 2:
        print("Usage: python learning_analyzer_agent.py <notebook_path>")
        sys.exit(1)
    
    notebook_path = 'examples/learning.ipynb'
    
    try:
        # Initialize analyzer
        analyzer = LearningAnalyzerAgent()
        
        # Analyze notebook
        content_map = analyzer.analyze(notebook_path)
        
        # Print results
        analyzer.print_content_map(content_map)
        
        # Save results
        output_path = notebook_path.replace(".ipynb", "_content_map.json")
        analyzer.save_content_map(content_map, output_path)
        
        print(f"\nAnalysis complete!")
        print(f"   Content map saved to: {output_path}")
        
    except FileNotFoundError:
        print(f"Error: Notebook file '{notebook_path}' not found.")
        sys.exit(1)
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)