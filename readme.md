# NBGrader Assignment Generator

Automated pipeline for converting learning materials into NBGrader-compatible programming assignments.

## Architecture

The system consists of two main pipelines:

### PATH A: Learning Notebook Pipeline

Converts pure learning/teaching notebooks into instructor assignments.

```
INPUT: Learning Notebook (teaching materials only)
    |
    v
1. LearningAnalyzerAgent
   - Extracts topics, concepts, learning objectives
   - Identifies difficulty level
   - Analyzes code examples
    |
    v
2. AssignmentPlannerAgent
   - Determines number of problems (2-6)
   - Plans difficulty distribution
   - Allocates points
   - Creates problem specifications
    |
    v
3. ProblemGeneratorAgent
   - Writes problem statements (markdown)
   - Creates instructions and examples
   - Generates hints
    |
    v
4. SolutionGeneratorAgent
   - Writes reference solutions
   - Includes imports and proper structure
   - Follows best practices
    |
    v
5. SolutionValidatorAgent
   - Executes code
   - Validates correctness
   - Reports errors
    |
    v
6. EnhancedTestPlannerAgent
   - Plans test categories
   - Creates difficulty progression
   - Identifies edge cases
    |
    v
7. AssignmentAssemblerAgent
   - Combines all components
   - Creates instructor notebook
   - Adds BEGIN/END SOLUTION markers
    |
    v
OUTPUT: Instructor Assignment Notebook
```

### PATH B: Semi-Ready Notebook Pipeline

Processes existing assignments that already have problems and solutions.

```
INPUT: Semi-Ready Notebook (has problems/solutions)
    |
    v
1. NotebookParser
   - Loads .ipynb file
    |
    v
2. AnalyzerAgent
   - Identifies cell types
   - Extracts points
   - Analyzes structure
    |
    v
3. TestGeneratorAgent
   - Generates visible and hidden tests
   - Uses test strategies if available
    |
    v
4. FormatterAgent
   - Adds nbgrader markers
   - Creates placeholders
   - Formats code
    |
    v
5. MetadataPlanner
   - Plans nbgrader metadata structure
   - Distributes points
    |
    v
6. MetadataInjector
   - Injects metadata into cells
   - Sets grade_id, points, locked status
    |
    v
7. ValidatorAgent
   - Checks nbgrader compliance
   - Reports errors/warnings
    |
    v
8. NotebookWriter
   - Saves formatted notebook
   - Creates backup
    |
    v
OUTPUT: NBGrader-Compatible Assignment
```

## Installation

```bash
pip install -r requirements.txt
```

Create `.env` file:

```
GROQ_API_KEY=your_api_key_here
GROQ_MODEL_NAME=llama-3.3-70b-versatile
MAX_TOKENS=4000
TEMPERATURE=0.3
DEBUG=true
```

## Usage

### Learning Notebook Pipeline

```bash
python learning_main.py input.ipynb
python learning_main.py input.ipynb --output custom.ipynb
python learning_main.py input.ipynb --skip-validation
python learning_main.py input.ipynb --quiet
```

### Semi-Ready Notebook Pipeline

```bash
python main.py input.ipynb
python main.py input.ipynb --output custom.ipynb
```

### Full Pipeline (Learning to NBGrader)

```bash
python learning_main.py learning.ipynb
python main.py output/learning_assignment.ipynb
```

## Project Structure

```
agents/
  learning_analyzer_agent.py
  assignment_planner_agent.py
  problem_generator_agent.py
  solution_generator_agent.py
  solution_validator_agent.py
  enhanced_test_planner_agent.py
  assignment_assembler_agent.py
  analyzer_agent.py
  test_generator_agent.py
  formatter_agent.py
  metadata_planner.py
  metadata_injector.py
  validator_agent.py

core/
  notebook_parser.py
  notebook_writer.py

utils/
  prompts.py

config.py
learning_main.py
main.py
requirements.txt
```

## Output Files

### PATH A Outputs

- `*_content_map.json` - Learning content analysis
- `*_assignment_plan.json` - Assignment structure
- `*_problems.json` - Generated problems
- `*_solutions.json` - Reference solutions
- `*_validation_report.json` - Solution validation
- `*_test_strategies.json` - Test plans
- `*_assignment.ipynb` - Instructor notebook
- `*_pipeline_report.json` - Pipeline execution report

### PATH B Outputs

- `*_analysis.json` - Structure analysis
- `*_metadata_plan.json` - Metadata plan
- `*_validation_report.json` - Validation results
- `*_backup.ipynb` - Original backup
- Final nbgrader-compatible notebook

## Configuration

Edit `config.py` or `.env`:

- `GROQ_API_KEY` - Required for LLM calls
- `GROQ_MODEL_NAME` - Model selection
- `MAX_TOKENS` - Token limit per call
- `TEMPERATURE` - Generation creativity
- `DEBUG` - Logging verbosity

## Requirements

- Python 3.8+
- nbformat
- groq
- python-dotenv
- nbgrader (for deployment)

## Common Issues

**Missing API Key**
Set `GROQ_API_KEY` in `.env` file

**Solution Validation Failures**
Check `*_validation_report.json` for details

**Import Errors in Generated Code**
Solution generator includes retries for import issues

**Nested JSON in Code**
Prompts prevent this; re-run solution generator if occurs

## License

[Add license]

## Support

Open an issue on GitHub for questions or bugs.