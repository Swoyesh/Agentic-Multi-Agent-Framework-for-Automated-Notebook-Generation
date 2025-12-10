# NBGrader Assignment Generator

One-command, fully autonomous conversion of any learning, draft Jupyter notebook into a complete, production-ready nbgrader assignment.

No LangChain • Pure Groq function-calling • Dynamic reasoning loop • Zero fixed steps

## Architecture

Link: https://drive.google.com/file/d/11zRjiZg0mrsVOHADrsU2zLLxgDxGBosz/view?usp=sharing

## Typical Execution Order (For complete learning notebook) (LLM decides dynamically)

1. parse_notebook → loads full notebook into context
2. analyze_learning_notebook → extracts topics & concepts
3. assignment_plan_generation → plans 5–8 problems with points
4. generate_problems → creates task headers & empty code cells
5. solution_generator → writes correct reference solutions
6. solution_validator → runs code & auto-fixes bugs
7. enhanced_test_planner → designs test strategy
8. test_generator → writes visible + hidden tests
9. formatter_agent → perfect ### BEGIN/END SOLUTION (no nesting!)
10. metadata_injector → adds grade_id, points, locked status
11. grader_converter → final nbgrader validation
12. write_final_notebook → saves final assignment → DON

## One-Command Usage

### Basic (recommended)
```bash
python planner_orchestration.py examples/learning.ipynb
```

### With options
```bash
python planner_orchestration.py examples/learning.ipynb --output my_assignment.ipynb --max-iter 50 --debug
python planner_orchestration.py examples/learning.ipynb --force-tests --quiet
```

## Installation
```bash
pip install -r requirements.txt
```

Create `.env` file:

```
GROQ_API_KEY=your_key_here
GROQ_MODEL_NAME=llama-3.3-70b-versatile
TEMPERATURE=0.2
MAX_ITER=50
DEBUG=true
```

## Project Structure

```
planner_orchestration.py

agents/
  planner_agent.py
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
  metadata_injector.py

utils/
  prompts.py
  notebook_utils.py
  tool_functions.py

config.py
requirements.txt
```

## Configuration

Edit `config.py` or `.env`:

- `GROQ_API_KEY` - Required for LLM calls
- `GROQ_MODEL_NAME` - Model selection
- `TEMPERATURE` - Generation creativity
- `MAX_ITER` - Max reasoning iterations
- `DEBUG` - Logging verbosity

## Requirements

- Python 3.8+
- nbformat
- groq
- python-dotenv
- nbgrader (for deployment)

## Features

- Fully autonomous — no human intervention needed
- Dynamic error recovery — LLM fixes its own mistakes
- Perfect nbgrader compliance guaranteed
- Zero duplicate/nested ### BEGIN SOLUTION markers
- Context-aware at every single step
- Detailed debug output when things go wrong
- Works with any Python / data-science learning notebook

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