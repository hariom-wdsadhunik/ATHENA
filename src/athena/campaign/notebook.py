"""Research Notebook & Markdown Report Generator for ATHENA Research Campaigns."""

import json
from pathlib import Path

from athena.campaign.models import CampaignRecord


class ResearchNotebookGenerator:
    """Generates standalone executable Jupyter Notebooks and executive Markdown reports."""

    def __init__(self, campaign_record: CampaignRecord, storage_dir: str = "artifacts/campaigns") -> None:
        self.record = campaign_record
        self.campaign_dir = Path(storage_dir) / campaign_record.campaign_id
        self.campaign_dir.mkdir(parents=True, exist_ok=True)

    def generate_markdown_summary(self) -> str:
        """Generate executive Markdown campaign summary report."""
        lines: list[str] = [
            f"# Executive Research Campaign Report: {self.record.name}",
            f"**Campaign ID**: `{self.record.campaign_id}`  ",
            f"**State**: `{self.record.state}`  ",
            f"**Created**: `{self.record.created_at}` | **Updated**: `{self.record.updated_at}`",
            "",
            "## 🎯 Research Questions",
        ]

        for q in self.record.questions:
            lines.append(f"- **[{q.question_id}]**: {q.text} *(Asset Class: `{q.target_asset_class}`)*")

        lines.extend([
            "",
            "## 🧪 Hypotheses & Conviction Evaluation",
            "| Hypothesis ID | Question | Conviction $P(H_1|D)$ | Bayes Factor $BF_{10}$ | Status |",
            "| :--- | :--- | :---: | :---: | :---: |",
        ])

        for h in self.record.hypotheses:
            lines.append(
                f"| `{h.hypothesis_id}` | `{h.parent_question_id}` | **{h.current_posterior:.4f}** | "
                f"`{h.bayes_factor_accumulated:.2f}` | **{h.status.value}** |"
            )

        lines.extend([
            "",
            "## 📊 Trial Execution Metrics",
            f"- **Completed Trials**: {len(self.record.completed_trials)}",
            f"- **Failed Trials**: {len(self.record.failed_trials)}",
            "",
            "---",
            "*ATHENA Quantitative Research Laboratory — Deterministic Campaign Execution*",
        ])

        summary_md = "\n".join(lines)
        with open(self.campaign_dir / "summary.md", "w", encoding="utf-8") as f:
            f.write(summary_md)

        return summary_md

    def generate_jupyter_notebook(self) -> Path:
        """Generate standalone executable Jupyter Notebook (.ipynb)."""
        cells = [
            {
                "cell_type": "markdown",
                "metadata": {},
                "source": [
                    f"# ATHENA Research Notebook: {self.record.name}\n",
                    f"Campaign `{self.record.campaign_id}` executable research record.\n",
                ],
            },
            {
                "cell_type": "code",
                "execution_count": None,
                "metadata": {},
                "outputs": [],
                "source": [
                    "import pandas as pd\n",
                    "import matplotlib.pyplot as plt\n",
                    "from athena.catalog.catalog import ExperimentCatalog\n",
                    "catalog = ExperimentCatalog()\n",
                    "print('Loaded ATHENA Catalog records:', len(catalog.list_all()))\n",
                ],
            },
            {
                "cell_type": "markdown",
                "metadata": {},
                "source": [
                    "## Hypothesis Conviction Summary\n",
                ],
            },
            {
                "cell_type": "code",
                "execution_count": None,
                "metadata": {},
                "outputs": [],
                "source": [
                    f"conviction_data = {json.dumps(self.record.bayes_conviction_summary, indent=2)}\n",
                    "df_conviction = pd.DataFrame(list(conviction_data.items()), columns=['Hypothesis', 'Posterior_Probability'])\n",
                    "df_conviction.plot(kind='bar', x='Hypothesis', y='Posterior_Probability', title='Hypothesis Conviction')\n",
                    "plt.show()\n",
                ],
            },
        ]

        notebook_content = {
            "cells": cells,
            "metadata": {
                "language_info": {"name": "python", "version": "3.11"},
            },
            "nbformat": 4,
            "nbformat_minor": 2,
        }

        nb_path = self.campaign_dir / "notebook.ipynb"
        with open(nb_path, "w", encoding="utf-8") as f:
            json.dump(notebook_content, f, indent=2)

        return nb_path
