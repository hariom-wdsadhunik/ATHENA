"""Report Generation Engine for ATHENA R001 — Market Session Structure Research Program.

Emits deterministic, 4-layer structured Markdown research reports from R001StudyResult instances,
including the mandatory Scientific Claim Firewall disclaimer block.
"""


from athena.research.r001.models import R001StudyResult, StatisticalResultStatus


class R001ReportGenerator:
    """Generates 4-layer Markdown research reports from complete R001StudyResult objects."""

    @staticmethod
    def generate_markdown_report(
        study_result: R001StudyResult,
        override_timestamp: str | None = None,
    ) -> str:
        """Generate a complete 4-layer Markdown report from an R001StudyResult.

        Args:
            study_result: Top-level study execution result model.
            override_timestamp: Optional fixed timestamp string for bitwise deterministic test assertions.

        Returns:
            Formatted Markdown report string.
        """
        ts = override_timestamp or study_result.execution_timestamp_utc
        git_rev = study_result.git_revision

        lines: list[str] = []

        # Document Header
        lines.append("# ATHENA RESEARCH PROGRAM R001 — FINAL STATISTICAL REPORT")
        lines.append(f"**Study ID**: `{study_result.study_id}`  ")
        lines.append(f"**Git Revision**: `{git_rev}`  ")
        lines.append(f"**Execution Timestamp (UTC)**: `{ts}`  ")
        lines.append(f"**Total Datasets Evaluated**: `{study_result.total_datasets}`  ")
        if study_result.provenance:
            lines.append(f"**Execution Mode**: `{study_result.provenance.execution_mode}`  ")
            lines.append(f"**Git Clean State**: `{'CLEAN' if study_result.provenance.is_git_clean else 'DIRTY'}`  ")
            if study_result.provenance.r001_spec_hash:
                lines.append(f"**Specification SHA-256**: `{study_result.provenance.r001_spec_hash[:16]}...`  ")
        lines.append("")

        # Layer 1: Empirical Observations Summary
        lines.append("## LAYER 1: EMPIRICAL OBSERVATIONS SUMMARY")
        lines.append("")
        lines.append("| Dataset ID | Symbol | Timeframe | Trading Days Analyzed | Start Date | End Date | SHA-256 |")
        lines.append("|------------|--------|-----------|-----------------------|------------|----------|---------|")
        for ds in study_result.dataset_results:
            ref = ds.dataset_ref
            lines.append(
                f"| `{ref.dataset_id}` | `{ref.symbol}` | `{ref.timeframe}` | {ds.sample_size_trading_days} | `{ref.start_timestamp[:10]}` | `{ref.end_timestamp[:10]}` | `{ref.sha256[:12]}...` |"
            )
        lines.append("")

        # Layer 2: Primary Hypothesis Statistical Test Results
        lines.append("## LAYER 2: PRIMARY HYPOTHESIS STATISTICAL TEST RESULTS")
        lines.append("")
        lines.append("| Dataset ID | Hypothesis | Status | Sample Size N | Test Statistic | Raw p-value | Local Adj p-value | Local Sig (α=0.01) | 95% BCa CI |")
        lines.append("|------------|------------|--------|---------------|----------------|-------------|-------------------|-------------------|------------|")
        for ds in study_result.dataset_results:
            d_id = ds.dataset_ref.dataset_id
            for h in [ds.h1, ds.h2, ds.h3, ds.h4, ds.h5]:
                status_str = f"`{h.status.value}`"
                if h.status == StatisticalResultStatus.VALID:
                    raw_p_str = f"{h.p_value_raw:.6e}" if h.p_value_raw < 1e-4 else f"{h.p_value_raw:.4f}"
                    loc_p_str = (
                        (f"{h.p_value_adjusted_local:.6e}" if h.p_value_adjusted_local < 1e-4 else f"{h.p_value_adjusted_local:.4f}")
                        if h.p_value_adjusted_local is not None
                        else "N/A"
                    )
                    sig_str = "YES" if h.is_significant_local else "NO"
                else:
                    raw_p_str = f"{h.p_value_raw:.4f} [{h.status.value.upper()}]"
                    loc_p_str = (
                        f"{h.p_value_adjusted_local:.4f} [{h.status.value.upper()}]"
                        if h.p_value_adjusted_local is not None
                        else "N/A"
                    )
                    sig_str = "NO (UNAVAILABLE)"

                if h.bca_ci and h.bca_ci.ci_lower is not None and h.bca_ci.ci_upper is not None:
                    ci_str = f"[{h.bca_ci.ci_lower:.4f}, {h.bca_ci.ci_upper:.4f}]"
                else:
                    ci_str = "N/A"
                lines.append(
                    f"| `{d_id}` | `{h.hypothesis_name}` | {status_str} | {h.sample_size_n} | {h.statistic_value:.4f} | {raw_p_str} | {loc_p_str} | {sig_str} | {ci_str} |"
                )
        lines.append("")

        # Layer 3: Controlled Methodological Validation Results
        lines.append("## LAYER 3: CONTROLLED METHODOLOGICAL VALIDATION RESULTS")
        lines.append("")
        lines.append("### Monte Carlo Methodological Validation ($MC_1$–$MC_5$)")
        if study_result.mc_validations:
            lines.append("| Validation ID | Hypothesis | Simulations | Sample Size | Empirical Rate | Expected Alpha / Power | Status |")
            lines.append("|---------------|------------|-------------|-------------|----------------|------------------------|--------|")
            for mc in study_result.mc_validations:
                lines.append(
                    f"| `{mc.validation_id}` | `{mc.hypothesis_name}` | {mc.simulation_count} | {mc.sample_size_n} | {mc.empirical_rejection_rate:.4f} | {mc.expected_alpha:.4f} | **{mc.status}** |"
                )
        else:
            lines.append("*No Monte Carlo validation runs attached to this study execution.*")
        lines.append("")

        # Layer 4: Global Confirmatory FWER & Scientific Synthesis
        lines.append("## LAYER 4: GLOBAL CONFIRMATORY FWER & SCIENTIFIC SYNTHESIS")
        lines.append("")
        g_fam = study_result.global_family_a
        lines.append(f"**Family A Confirmatory FWER Threshold (α)**: `{g_fam.alpha}`  ")
        lines.append(f"**Total Primary Hypothesis Tests in Global Family**: `{g_fam.total_tests}` (14 Datasets × 5 Hypotheses)  ")
        lines.append(f"**Globally Significant Tests After Holm-Bonferroni Step-Down**: `{g_fam.significant_count}` / `{g_fam.total_tests}`  ")
        lines.append("")

        # Check if any unit has non-valid status or pending methodology
        has_non_valid = any(h.status != StatisticalResultStatus.VALID for h in g_fam.hypotheses)
        if has_non_valid:
            lines.append("> [!WARNING]")
            lines.append(
                "> **GLOBAL CONFIRMATORY SYNTHESIS SUPPRESSED**: Non-valid unit status (INSUFFICIENT_DATA, DEGENERATE, INVALID_INPUT, or pending methodology) detected in Family A test matrix. Confirmatory statistical claims cannot be made. Results must be interpreted strictly as non-confirmatory exploration."
            )
            lines.append("")

        lines.append("### Global Family A Holm-Bonferroni Summary")
        lines.append("")
        lines.append("| Dataset ID | Hypothesis | Status | Raw p-value | Global Adj p-value | Global Sig (α=0.01) |")
        lines.append("|------------|------------|--------|-------------|--------------------|---------------------|")
        for h in g_fam.hypotheses:
            status_str = f"`{h.status.value}`"
            if h.status == StatisticalResultStatus.VALID:
                raw_p_str = f"{h.p_value_raw:.6e}" if h.p_value_raw < 1e-4 else f"{h.p_value_raw:.4f}"
                g_p_str = (
                    (f"{h.p_value_adjusted_global:.6e}" if h.p_value_adjusted_global < 1e-4 else f"{h.p_value_adjusted_global:.4f}")
                    if h.p_value_adjusted_global is not None
                    else "N/A"
                )
                g_sig_str = "**YES**" if h.is_significant_global else "NO"
            else:
                raw_p_str = f"{h.p_value_raw:.4f} [{h.status.value.upper()}]"
                g_p_str = (
                    f"{h.p_value_adjusted_global:.4f} [{h.status.value.upper()}]"
                    if h.p_value_adjusted_global is not None
                    else "N/A"
                )
                g_sig_str = "NO (UNAVAILABLE)"

            lines.append(f"| `{h.dataset_id}` | `{h.hypothesis_name}` | {status_str} | {raw_p_str} | {g_p_str} | {g_sig_str} |")
        lines.append("")

        # Mandatory Scientific Claim Firewall Disclaimer
        lines.append("---")
        lines.append("## SCIENTIFIC CLAIM FIREWALL DISCLAIMER")
        lines.append("")
        lines.append("> [!IMPORTANT]")
        lines.append("> **GOVERNANCE NOTICE**: This report presents non-parametric statistical hypothesis evaluation on controlled historical market session structures.")
        lines.append("> ")
        lines.append("> 1. **NOT TRADING ADVICE / NO STRATEGY INFERENCE**: Statistical significance in session volatility, SDER, reversal frequency, breakout frequency, or PBER does NOT constitute a profitable trading strategy, edge, signal, or execution parameter setup.")
        lines.append("> 2. **NO PARAMETER OPTIMIZATION**: No trading rules, stop losses, take profits, entry triggers, or broker execution parameters were optimized or tested.")
        lines.append("> 3. **NO REAL-CORPUS INFERENTIAL CONFIRMATION**: All results in this report are subject to scientific governance approval.")
        lines.append("")

        return "\n".join(lines)
