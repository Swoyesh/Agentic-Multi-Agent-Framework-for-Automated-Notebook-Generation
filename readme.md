# NBGrader Assignment Generator

**Python • Groq • nbformat • License**

One-command, fully autonomous conversion of any learning or draft Jupyter notebook into a complete, production-ready **nbgrader** assignment.

**No LangChain • Pure Groq function-calling • Dynamic reasoning loop • Zero fixed steps**

**Features • Architecture • Quick Start • Project Structure • Configuration**

---

## Table of Contents

- [Overview](#overview)
- [Features](#features)
- [Architecture](#architecture)
- [Available Agents/Tools](#available-agentstools)
- [Quick Start](#quick-start)
  - [Prerequisites](#prerequisites)
  - [Installation](#installation)
  - [Usage](#usage)
- [Project Structure](#project-structure)
- [Configuration](#configuration)
- [Requirements](#requirements)
- [Common Issues](#common-issues)
- [Contributing](#contributing)
- [License](#license)
- [Support](#support)

---

## Overview

**NBGrader Assignment Generator** is an AI-powered tool that transforms any educational Jupyter notebook (lectures, examples, drafts) into a fully structured, **nbgrader-compatible** assignment notebook.

Using Groq's fast LLM inference and structured function calling, it autonomously:

- Analyzes content to extract key concepts  
- Plans graded problems  
- Generates tasks, solutions, and rigorous tests  
- Validates code execution  
- Ensures perfect nbgrader formatting  

Built for educators and course developers, it eliminates manual assignment creation while guaranteeing compliance and correctness.

---

## Features

### Fully Autonomous Generation

- One single command: from input notebook → complete assignment  
- Dynamic reasoning loop with self-correction and validation  
- No predefined rigid pipeline — adapts to notebook complexity  

### Agent-Based Workflow

- 14 specialized agents using Groq function calling  
- Automatic error recovery and iteration until perfection  
- Context preserved across all steps  

### nbgrader Perfection

- Precise `### BEGIN/END SOLUTION` markers (no nesting or duplicates)  
- Proper `grade_id`, points, locked cells  
- Visible and hidden tests  
- Final validation step ensures compatibility  

### Intelligent Components

- Concept extraction from markdown and code  
- Problem planning (5–8 problems with balanced points)  
- Solution generation with execution validation and auto-fixing  
- Comprehensive test design (edge cases, assertions)  

### Powered by Groq

- Ultra-fast inference (Llama-3.3-70b)  
- Structured outputs via native function calling  
- Low temperature for reliable, deterministic results  

---

## Architecture

![Project Architecture](static/nbgrader_notebook_architecture.png)

## Available Agents / Tools

The system is composed of multiple specialized agents, each responsible for a clearly defined task in the assignment generation pipeline. All agents are orchestrated by a central planner and communicate via Groq’s structured function-calling interface.

- **Notebook Parser Agent**  
  Parses the input Jupyter notebook, normalizes cells, and extracts markdown and code content.

- **Concept Extraction Agent**  
  Analyzes markdown explanations and code patterns to identify key concepts and learning objectives.

- **Problem Planning Agent**  
  Designs the overall assignment structure, including the number of problems, difficulty levels, and point distribution.

- **Task Generator Agent**  
  Generates student-facing problem statements aligned with extracted concepts.

- **Solution Generator Agent**  
  Produces high-quality reference solutions for each problem.

- **Test Generator Agent**  
  Creates visible and hidden tests, including edge cases and assertion-based checks.

- **Execution Validator Agent**  
  Executes generated solutions and tests to ensure correctness and runtime safety.

- **NBGrader Metadata Validator Agent**  
  Ensures strict compliance with nbgrader requirements such as `grade_id`, `points`, `locked` cells, and solution markers.

- **Assignment Assembler Agent**  
  Assembles all validated components into a final nbgrader-compatible assignment notebook.

---

## Quick Start

### Prerequisites

- Python 3.9 or higher  
- Jupyter Notebook / JupyterLab  
- nbgrader installed and configured  
- A Groq API key with access to LLM inference  

### Installation

Clone the repository and install dependencies:

```bash
git clone https://github.com/your-org/nbgrader-assignment-generator.git
cd nbgrader-assignment-generator
pip install -r requirements.txt
```

### Usage

Run the generator with a single command:

```bash
python generate_assignment.py \
  --input notebooks/lecture.ipynb \
  --output assignments/assignment01.ipynb
```

The system will automatically analyze the input notebook, generate problems, solutions, and tests, and output a fully validated nbgrader assignment.

## Project Structure

```text
LEARNING_NOTEBOOK/
├── agents/
│   ├── __pycache__/
│   ├── analyzer_agent.py
│   ├── assignment_assembler_agent.py
│   ├── assignment_planner_agent.py
│   ├── enhanced_test_planner_agent.py
│   ├── executor.py
│   ├── formatter_agent.py
│   ├── learning_analyzer_agent.py
│   ├── metadata_planner.py
│   ├── planner_agent.py
│   ├── problem_generator_agent.py
│   ├── solution_generator_agent.py
│   ├── solution_validator_agent.py
│   ├── test_generator_agent.py
│   └── validator_agent.py
│
├── core/
│   ├── __pycache__/
│   ├── assignment_pipeline.py
│   ├── learning_notebook_pipeline.py
│   ├── metadata_injector.py
│   ├── notebook_classifier.py
│   ├── notebook_parser.py
│   └── notebook_writer.py
│
├── examples/
│   ├── output/
│   ├── reports/
│   ├── assignment.ipynb
│   ├── ea.ipynb
│   ├── final_output.ipynb
│   ├── learning.ipynb
│   ├── new_assmt.ipynb
│   └── newtest.ipynb
│
├── utils/
│   ├── __pycache__/
│   ├── notebook_utils.py
│   ├── prompts.py
│   └── solution_test_runner.py
│
├── tool_functions.py
├── planner_orchestration.py
├── main.py
├── config.py
├── .env
└── .gitignore
```

## Configuration

Configuration is managed via environment variables or a central configuration file.

### Key Options

- **GROQ_API_KEY**  
  API key used for Groq inference.

- **MODEL_NAME**  
  LLM model to use.  
  Default: `llama-3.3-70b`

- **MAX_PROBLEMS**  
  Maximum number of problems generated per assignment.

- **DEFAULT_POINTS**  
  Default point allocation per problem.

---

## Requirements

- groq  
- nbformat  
- nbgrader  
- jupyter  
- python-dotenv  

---

## Common Issues

### Invalid nbgrader metadata  
Ensure nbgrader is correctly installed and that the metadata schema is up to date.

### Execution failures  
Errors are automatically retried; however, some notebooks may require manual cleanup of unsupported or environment-specific code.

### Missing API key  
Verify that the `GROQ_API_KEY` environment variable is correctly set.

---

## Contributing

Contributions are welcome. Please follow these steps:

1. Fork the repository  
2. Create a feature branch  
3. Add tests for new functionality  
4. Submit a pull request with a clear and concise description  