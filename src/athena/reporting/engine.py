"""Research Report Engine facade for ATHENA v2.

Coordinates data model assembly, SVG visualization generation, and pluggable rendering
into Markdown, HTML, and JSON report artifacts.
"""

from pathlib import Path
from typing import Any

from athena.config import ExperimentConfig
from athena.core.exceptions import ReportingError
from athena.models.research import ValidationResult
from athena.reporting.builder import EnhancedReportBuilder
from athena.reporting.models import EnhancedReportData
from athena.reporting.renderers import (
    HTMLReportRenderer,
    JSONReportRenderer,
    MarkdownReportRenderer,
)
from athena.simulation.result import SimulationResult


class ResearchReportEngine:
    """Institutional-grade quantitative research report generation facade."""

    def __init__(self, builder: EnhancedReportBuilder | None = None) -> None:
        self.builder = builder or EnhancedReportBuilder()
        self.md_renderer = MarkdownReportRenderer()
        self.html_renderer = HTMLReportRenderer()
        self.json_renderer = JSONReportRenderer()

    def generate_report_data(
        self,
        config: ExperimentConfig,
        sim_result: SimulationResult,
        val_result: ValidationResult,
        dataset_metadata: dict[str, Any] | None = None,
        feature_metadata: dict[str, Any] | None = None,
        execution_time: float = 0.0,
    ) -> EnhancedReportData:
        """Construct full EnhancedReportData object."""
        return self.builder.build(
            config=config,
            sim_result=sim_result,
            val_result=val_result,
            dataset_metadata=dataset_metadata,
            feature_metadata=feature_metadata,
            execution_time=execution_time,
        )

    def generate_reports(
        self,
        config: ExperimentConfig,
        sim_result: SimulationResult,
        val_result: ValidationResult,
        output_dir: str | Path,
        dataset_metadata: dict[str, Any] | None = None,
        feature_metadata: dict[str, Any] | None = None,
        execution_time: float = 0.0,
    ) -> dict[str, Path]:
        """Generate Markdown, HTML, and JSON research report artifacts.

        Args:
            config: ExperimentConfig model.
            sim_result: SimulationResult from backtest simulator.
            val_result: ValidationResult from statistical validator.
            output_dir: Target output directory path.
            dataset_metadata: Optional dataset properties dictionary.
            feature_metadata: Optional feature pipeline dictionary.
            execution_time: Wall-clock execution runtime in seconds.

        Returns:
            Dictionary mapping artifact names ('report_md', 'tearsheet_html', 'report_json') to written file Paths.

        Raises:
            ReportingError: If file writing fails.
        """
        out_path = Path(output_dir)
        try:
            out_path.mkdir(parents=True, exist_ok=True)

            report_data = self.generate_report_data(
                config=config,
                sim_result=sim_result,
                val_result=val_result,
                dataset_metadata=dataset_metadata,
                feature_metadata=feature_metadata,
                execution_time=execution_time,
            )

            md_content = self.md_renderer.render(report_data)
            html_content = self.html_renderer.render(report_data)
            json_content = self.json_renderer.render(report_data)

            md_file = out_path / "report.md"
            html_file = out_path / "tearsheet.html"
            json_file = out_path / "report.json"

            md_file.write_text(md_content, encoding="utf-8")
            html_file.write_text(html_content, encoding="utf-8")
            json_file.write_text(json_content, encoding="utf-8")

            return {
                "report_md": md_file.resolve(),
                "tearsheet_html": html_file.resolve(),
                "report_json": json_file.resolve(),
            }
        except Exception as err:
            raise ReportingError(f"Failed to generate research reports at {output_dir}: {err}") from err
