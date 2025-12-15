from typing import Dict, Any, List, Optional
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
from agents.formatter_agent import FormatterAgent
from agents.metadata_planner import MetadataPlanner
from agents.validator_agent import ValidatorAgent
from core.metadata_injector import MetadataInjector
from core.notebook_writer import NotebookWriter
from utils.solution_test_runner import generated_code_tester, format_test_report


def parse_notebook(input_path: str) -> Dict[str, Any]:
    """Parse notebook file"""
    parser = NotebookParser()
    notebook_data = parser.parse(input_path)
    print(f"📖 Parsed notebook: {len(notebook_data.get('cells', []))} cells")
    return notebook_data


def analyze_learning_notebook(input_path: str) -> Dict[str, Any]:
    """Analyze learning content"""
    agent = LearningAnalyzerAgent()
    content_map = agent.analyze(input_path)
    print(f"📊 Found {len(content_map.get('topics', []))} topics")
    return content_map


def assignment_plan_generation(content_map: Dict[str, Any]) -> Dict[str, Any]:
    """Plan assignment structure"""
    agent = AssignmentPlannerAgent()
    assignment_plan = agent.plan_assignment(content_map)
    print(f"📋 Planned {len(assignment_plan.get('problems', []))} problems")
    return assignment_plan


def generate_problems(assignment_plan: Dict[str, Any], content_map: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Generate problem statements"""
    agent = ProblemGeneratorAgent()
    problems = agent.generate_all_problems(assignment_plan, content_map)
    print(f"📝 Generated {len(problems)} problems")
    return problems


def solution_generator(problems: List[Dict[str, Any]], assignment_plan: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Generate solutions"""
    agent = SolutionGeneratorAgent()
    solutions = agent.generate_all_solutions(problems, assignment_plan)
    print(f"💻 Generated {len(solutions)} solutions")
    return solutions


def solution_validator(solutions: List[Dict[str, Any]], problems: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Validate solutions"""
    agent = SolutionValidatorAgent()
    validation_report = agent.validate_all_solutions(solutions, problems)
    valid_count = validation_report.get('valid_solutions', 0)
    total = validation_report.get('total_solutions', 0)
    print(f"✅ Validated: {valid_count}/{total} solutions valid")
    return validation_report


def enhanced_test_planner(
    problems: List[Dict[str, Any]], 
    assignment_plan: Dict[str, Any], 
    solutions: List[Dict[str, Any]], 
    content_map: Dict[str, Any]
) -> List[Dict[str, Any]]:
    """Plan test strategies"""
    agent = EnhancedTestPlannerAgent()
    test_strategies = agent.plan_all_tests(problems, assignment_plan, solutions, content_map)
    print(f"🧪 Planned {len(test_strategies)} test strategies")
    return test_strategies


def assignment_assembler(
    assignment_plan: Dict[str, Any],
    problems: List[Dict[str, Any]],
    solutions: List[Dict[str, Any]],
    content_map: Dict[str, Any],
    output_path: str
) -> Dict[str, Any]:
    """Assemble notebook"""
    agent = AssignmentAssemblerAgent()
    assembly_report = agent.assemble(
        assignment_plan=assignment_plan,
        problems=problems,
        solutions=solutions,
        content_map=content_map,
        output_path=output_path
    )
    print(f"📦 Assembled notebook: {assembly_report.get('total_cells', 0)} cells")
    
    # Return the assembled notebook by parsing it
    parser = NotebookParser()
    notebook_data = parser.parse(output_path)
    return notebook_data


def analyze_notebook(notebook_data: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Analyze notebook structure"""
    agent = AnalyzerAgent()
    analysis = agent.analyze_notebook(notebook_data)
    print(f"🔍 Analyzed {len(analysis)} cells")
    return analysis


def test_generator(
    notebook_data: Dict[str, Any], 
    result_analysis: List[Dict[str, Any]], 
    test_strategy: Optional[List[Dict[str, Any]]] = None
) -> Dict[str, Any]:
    """Generate tests"""
    agent = TestGeneratorAgent()
    notebook_with_tests, test_metadata = agent.generate_tests(
        notebook_data, 
        result_analysis, 
        test_strategy=test_strategy
    )
    cells_added = len(notebook_with_tests.get('cells', [])) - len(notebook_data.get('cells', []))
    print(f"🧪 Added {cells_added} test cells")
    return notebook_with_tests


def format_notebook(
    notebook_data: Dict[str, Any],
    analysis_result: List[Dict[str, Any]]
) -> Dict[str, Any]:
    """Format notebook cells"""
    # Need metadata plan for formatting
    planner = MetadataPlanner()
    metadata_plan = planner.plan_metadata(notebook_data, analysis_result)
    
    agent = FormatterAgent()
    formatted_notebook, format_report = agent.format_notebook(notebook_data, metadata_plan)
    print(f"🎨 Formatted {format_report['statistics']['formatted_cells']} cells")
    return formatted_notebook


def metadata_planner_injector(
    notebook_with_test: Dict[str, Any], 
    analysis_result: List[Dict[str, Any]]
) -> Dict[str, Any]:
    """Plan and inject metadata"""
    planner = MetadataPlanner()
    metadata_plan = planner.plan_metadata(notebook_with_test, analysis_result)
    print(f"📋 Planned metadata for {len(metadata_plan)} cells")
    
    injector = MetadataInjector()
    final_notebook = injector.inject_metadata(notebook_with_test, metadata_plan)
    print(f"💉 Injected metadata")
    return final_notebook


def notebook_validator(final_notebook: Dict[str, Any]) -> Dict[str, Any]:
    """Validate notebook"""
    agent = ValidatorAgent()
    validation_report = agent.validate_notebook(final_notebook)
    is_valid = validation_report.get('is_valid', False)
    issues = len(validation_report.get('issues', []))
    print(f"✅ Validation: {'PASS' if is_valid else 'FAIL'} ({issues} issues)")
    return validation_report


def create_notebook(final_notebook: Dict[str, Any], output_path: str, backup: bool = True) -> str:
    """Write notebook to disk"""
    writer = NotebookWriter()
    output_file = writer.write(final_notebook, output_path, backup=backup)
    print(f"💾 Notebook saved: {output_file}")
    return output_file

def testing_generation(notebook_data: Dict[str, Any], analysis: Dict[str, Any]) -> Dict[str, Any]:
    """Test generated solution and test"""
    test_result = generated_code_tester(notebook_data, analysis)
    print(format_test_report(test_result))
    return test_result