"""Reporting Tearsheet Engine for ATHENA v2.

Compiles simulation outputs and statistical validation results into standalone Markdown and HTML tearsheets.
Delegates to ResearchReportEngine to generate rich, publication-quality research reports with full visualization suites.
"""

from pathlib import Path
from typing import Any

from athena.config import ExperimentConfig
from athena.core.exceptions import ReportingError
from athena.reporting.engine import ResearchReportEngine
from athena.simulation.result import SimulationResult


class ReportGenerator:
    """Generates Markdown, JSON, and HTML research reports for ATHENA v2 experiments."""

    def __init__(self, engine: ResearchReportEngine | None = None) -> None:
        self.engine = engine or ResearchReportEngine()

    def generate_markdown_report(
        self,
        validation_result: Any,
        sim_result: SimulationResult,
        output_path: str | Path,
        config: ExperimentConfig | None = None,
    ) -> Path:
        """Generate Markdown research summary report.

        Args:
            validation_result: ValidationResult or validation object.
            sim_result: SimulationResult object.
            output_path: Target output file path.
            config: Optional ExperimentConfig object.

        Returns:
            Absolute Path to generated file.

        Raises:
            ReportingError: If file writing fails.
        """
        file_path = Path(output_path)
        try:
            file_path.parent.mkdir(parents=True, exist_ok=True)
            report_data = self.engine.generate_report_data(
                config=config,
                sim_result=sim_result,
                val_result=validation_result,
            )
            content = self.engine.md_renderer.render(report_data)
            file_path.write_text(content, encoding="utf-8")
            return file_path.resolve()
        except Exception as err:
            raise ReportingError(f"Failed to generate Markdown report at {output_path}: {err}") from err

    def generate_json_report(
        self,
        validation_result: Any,
        sim_result: SimulationResult,
        output_path: str | Path,
        config: ExperimentConfig | None = None,
    ) -> Path:
        """Generate JSON summary report.

        Args:
            validation_result: ValidationResult or validation object.
            sim_result: SimulationResult object.
            output_path: Target output file path.
            config: Optional ExperimentConfig object.

        Returns:
            Absolute Path to written file.
        """
        file_path = Path(output_path)
        try:
            file_path.parent.mkdir(parents=True, exist_ok=True)
            report_data = self.engine.generate_report_data(
                config=config,
                sim_result=sim_result,
                val_result=validation_result,
            )
            content = self.engine.json_renderer.render(report_data)
            file_path.write_text(content, encoding="utf-8")
            return file_path.resolve()
        except Exception as err:
            raise ReportingError(f"Failed to generate JSON report at {output_path}: {err}") from err

    def generate_tearsheet(
        self,
        validation_result: Any,
        sim_result: SimulationResult,
        output_path: str | Path,
        config: ExperimentConfig | None = None,
    ) -> Path:
        """Generate standalone HTML tearsheet report.

        Args:
            validation_result: ValidationResult or validation object.
            sim_result: SimulationResult object.
            output_path: Target output HTML file path.
            config: Optional ExperimentConfig object.

        Returns:
            Absolute Path to written HTML file.
        """
        file_path = Path(output_path)
        try:
            file_path.parent.mkdir(parents=True, exist_ok=True)
            report_data = self.engine.generate_report_data(
                config=config,
                sim_result=sim_result,
                val_result=validation_result,
            )
            content = self.engine.html_renderer.render(report_data)
            file_path.write_text(content, encoding="utf-8")
            return file_path.resolve()
        except Exception as err:
            raise ReportingError(f"Failed to generate HTML tearsheet at {output_path}: {err}") from err
