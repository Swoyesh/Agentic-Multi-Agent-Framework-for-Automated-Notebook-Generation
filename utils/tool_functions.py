from config import Config
from core.notebook_parser import NotebookParser
from agents.learning_analyzer_agent import LearningAnalyzerAgent
from agents.analyzer_agent import AnalyzerAgent
from agents.assignment_planner_agent import AssignmentPlannerAgent
from agents.problem_generator_agent import ProblemGeneratorAgent
from agents.solution_generator_agent import SolutionGeneratorAgent
from agents.solution_validator_agent import SolutionValidatorAgent
from agents.enhanced_test_planner_agent import EnhancedTestPlannerAgent
from agents.assignment_assembler_agent import AssignmentAssemblerAgent
from agents.test_generator_agent import TestGeneratorAgent
# from agents.formatter_agent import FormatterAgent
from agents.metadata_planner import MetadataPlanner
from agents.validator_agent import ValidatorAgent
from core.metadata_injector import MetadataInjector
from core.notebook_writer import NotebookWriter
from core.notebook_parser import NotebookParser
from typing import Dict, Any, List, Optional

def analyze_notebook(notebook_data: Dict[str, Any]):
    agent = AnalyzerAgent()
    analysis = agent.analyze_notebook(notebook_data)
    return analysis

def analyze_learning_notebook(input_path: str):
    agent = LearningAnalyzerAgent()
    content_map = agent.analyze(str(input_path))
    return content_map

def assignment_plan_generation(content_map: Dict[str, Any]):
    agent = AssignmentPlannerAgent()
    assignment_plan = agent.plan_assignment(content_map)
    return assignment_plan

def generate_problems(assignment_plan: Dict[str, Any], content_map: Dict[str, Any]):
    agent = ProblemGeneratorAgent()
    problems_info = agent.generate_all_problems(assignment_plan, content_map)
    return problems_info

def solution_generator(problems: Dict[str, Any], assignment_plan: Dict[str, Any]):
    agent = SolutionGeneratorAgent
    solution_info = agent.generate_all_solutions(problems, assignment_plan)
    return solution_info

def solution_validator(solutions: Dict[str, Any], problems: Dict[str, Any]):
    agent = SolutionValidatorAgent()
    validation_report = agent.validate_all_solutions(solutions, problems)
    return validation_report

def enhanced_test_planner(problems: Dict[str, Any], assignment_plan: Dict[str, Any], solutions: Dict[str, Any], content_map: Dict[str, Any]):
    agent = EnhancedTestPlannerAgent()
    test_strategies = agent.plan_all_tests(problems, assignment_plan, solutions, content_map)
    return test_strategies

def parse_notebook(input_path: str):
    parser = NotebookParser()
    notebook_data = parser.parse(input_path)

def test_generator(notebook_data: Dict[str, Any], result_analysis: List[Dict[str, Any]], test_strategy: Optional[Dict[str, Any]]):
    agent = TestGeneratorAgent()
    test_strategies = agent.generate_tests(notebook_data, result_analysis, test_strategy)
    return test_strategies

def test_generator(notebook_data: Dict[str, Any], result_analysis: List[Dict[str, Any]], test_strategy: Optional[Dict[str, Any]]):
    agent = TestGeneratorAgent()
    test_strategies = agent.generate_tests(notebook_data, result_analysis, test_strategy)
    return test_strategies

def metadata_planner_injector(notebook_with_test: Dict[str, Any], analysis_result: List[Dict[str, Any]]):
    agent = MetadataPlanner()
    metadata_plan = agent.plan_metadata(notebook_with_test, analysis_result)
    final_notebook = MetadataInjector.inject_metadata(notebook_with_test, metadata_plan)
    return final_notebook

def notebook_validator(final_notebook: Dict[str, Any]):
    agent = ValidatorAgent()
    validation_report = agent.validate_notebook(final_notebook)
    return validation_report

def create_notebook(final_notebook: Dict[str, Any], output_path: str, backup = True):
    output_file = NotebookWriter.write(final_notebook, output_path, backup=True)
    print(f"   ✓ Notebook saved: {output_file}")