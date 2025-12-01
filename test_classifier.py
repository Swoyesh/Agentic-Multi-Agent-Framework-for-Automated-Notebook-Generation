"""
Test the notebook classifier
"""

from core.notebook_parser import NotebookParser
from core.notebook_classifier import NotebookClassifier


def test_classifier(notebook_path: str):
    """Test classifier on a notebook"""
    
    print(f"\n{'=' * 70}")
    print(f"Testing: {notebook_path}")
    print(f"{'=' * 70}")
    
    # Parse notebook
    parser = NotebookParser()
    notebook_data = parser.parse(notebook_path)
    
    # Classify
    classifier = NotebookClassifier()
    result = classifier.classify(notebook_data)
    
    # Print results
    print(f"\n{'=' * 70}")
    print(f"CLASSIFICATION RESULTS")
    print(f"{'=' * 70}")
    print(f"Type: {result.notebook_type.upper()}")
    print(f"Confidence: {result.confidence:.2%}")
    print(f"\nReasoning:")
    for reason in result.reasoning:
        print(f"  • {reason}")
    
    print(f"\nKey Metrics:")
    print(f"  • Problem statements: {result.metrics['problem_statements']}")
    print(f"  • Solution markers: {result.metrics['solution_markers']}")
    print(f"  • Teaching ratio: {result.metrics['teaching_ratio']:.1%}")
    print(f"  • NBGrader metadata: {result.metrics['has_nbgrader_metadata']}")
    print(f"{'=' * 70}\n")


if __name__ == "__main__":
    import sys
    
    test_classifier('examples/assignment.ipynb')
    test_classifier('examples/learning.ipynb')