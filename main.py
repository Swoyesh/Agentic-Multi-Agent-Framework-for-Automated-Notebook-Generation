import argparse
import sys
from pathlib import Path
from core.assignment_pipeline import AssignmentPipeline
from core.notebook_parser import NotebookParser
from core.notebook_classifier import NotebookClassifier
import json
from pathlib import Path
from core.learning_notebook_pipeline import LearningPipeline

def main():
    parser = argparse.ArgumentParser(
        description="Generate NBGrader-ready assignment from draft or learning notebook"
    )
    parser.add_argument(
        "input",
        type=str,
        help="Path to input notebook (.ipynb)"
    )
    parser.add_argument(
        "-o", "--output",
        type=str,
        help="Output notebook path (default: <input>_complete.ipynb)"
    )
    parser.add_argument(
        "-fo", "--final_output",
        type=str,
        help="Output notebook path (default: <input>_final_complete.ipynb)"
    )
    parser.add_argument(
        "--no-validate",
        action="store_true",
        help="Skip final validation step (faster)"
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Minimal output"
    )

    args = parser.parse_args()

    input_path = Path(args.input)

    if args.output:
        output_path = Path(args.output)
    else:
        output_path = input_path.with_name(input_path.stem + "_complete.ipynb")

    if not input_path.exists():
        print(f"Error: File not found: {input_path}")
        sys.exit(1)

    if not input_path.suffix == ".ipynb":
        print("Error: Input must be a .ipynb file")
        sys.exit(1)

    test_strategy = None

    notebook_data = NotebookParser().parse(str(input_path))
    classification_result = NotebookClassifier().classify(notebook_data)

    final_type = classification_result.notebook_type

    if final_type == "learning":
        results = LearningPipeline().run(input_notebook=input_path, output_dir=output_path)
        new_input_path = Path(results['steps']['7_assembly']['output'])
        test_strategy = json.loads(Path(results['steps']['6_test_planning']['output']).read_text())

        pipeline = AssignmentPipeline(validate=not args.no_validate)

        result = pipeline.process_notebook(
            input_path=str(new_input_path),
            output_path=args.final_output,
            test_strategy=test_strategy
        )

        if not args.quiet:
            if result.get("success"):
                print(f"SUCCESS!")
                print(f"Output: {result['output_path']}")
                print(f"Report: {result['report_path']}")
                print(f"Total points: {result['total_points']}")
                print(f"Time: {result['elapsed_time']:.1f}s")
            else:
                print("PIPELINE FAILED")
                print(result.get("error", "Unknown error"))
                sys.exit(1)

    elif final_type == "semi_ready":

        pipeline = AssignmentPipeline(validate=not args.no_validate)
    
        result = pipeline.process_notebook(
            input_path=str(input_path),
            output_path=args.final_output,
            test_strategy=test_strategy
        )
    
        if not args.quiet:
            if result.get("success"):
                print(f"SUCCESS!")
                print(f"Output: {result['output_path']}")
                print(f"Report: {result['report_path']}")
                print(f"Total points: {result['total_points']}")
                print(f"Time: {result['elapsed_time']:.1f}s")
            else:
                print("PIPELINE FAILED")
                print(result.get("error", "Unknown error"))
                sys.exit(1)


if __name__ == "__main__":
    main()