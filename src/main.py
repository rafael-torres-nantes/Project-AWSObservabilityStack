"""Main CLI entry point for AWS Observability Stack."""

import sys
from pathlib import Path

import click
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from config.settings import settings
from src.collectors import (
    CloudWatchCollector,
    CostExplorerCollector,
    LambdaCollector,
    LogsInsightsCollector,
    XRayCollector,
)
from src.analyzers import CostAnalyzer, HealthAnalyzer, PerformanceAnalyzer
from src.reporters import XlsxReporter
from src.utils.date_utils import get_date_range
from src.utils.logger import setup_logger

console = Console()
logger = setup_logger("main")


@click.group()
@click.version_option(version="1.0.0")
def cli():
    """AWS Observability Stack — Monitoring, debugging, and cost analysis for AWS."""
    pass


@cli.command()
@click.option("--months", "-m", default=settings.REPORT_MONTHS, type=int, help="Number of months to analyze (default: 3)")
@click.option("--output", "-o", default=None, type=str, help="Output filename for the report")
@click.option("--skip-xray", is_flag=True, help="Skip X-Ray trace collection (faster)")
@click.option("--skip-logs", is_flag=True, help="Skip CloudWatch Logs analysis (faster)")
def report(months: int, output: str, skip_xray: bool, skip_logs: bool):
    """Generate a full observability report (.xlsx) for the last N months."""
    console.print(Panel.fit(
        f"[bold blue]AWS Observability Report[/bold blue]\n"
        f"Analyzing the last [bold]{months}[/bold] months",
        border_style="blue",
    ))

    date_range = get_date_range(months)
    console.print(f"📅 Period: {date_range.label}")

    # --- Collect Data ---
    console.print("\n[bold]Phase 1: Collecting data...[/bold]")

    # Cost Explorer
    console.print("  💰 Collecting cost data...")
    cost_collector = CostExplorerCollector()
    cost_by_service = cost_collector.get_cost_by_service(date_range)
    cost_by_tag = cost_collector.get_cost_by_tag(date_range)
    cost_forecast = cost_collector.get_cost_forecast()

    # Lambda
    console.print("  ⚡ Collecting Lambda metrics...")
    lambda_collector = LambdaCollector()
    lambda_report = lambda_collector.get_all_functions_report(date_range)

    # CloudWatch Alarms
    console.print("  🔔 Collecting CloudWatch alarms...")
    cw_collector = CloudWatchCollector()
    alarms_df = cw_collector.get_alarms_summary()

    # X-Ray (optional)
    xray_services = []
    xray_traces = None
    if not skip_xray:
        console.print("  🔍 Collecting X-Ray traces...")
        xray_collector = XRayCollector()
        xray_traces = xray_collector.get_trace_summaries(date_range)
        xray_services = xray_collector.get_service_graph(date_range)

    # Logs Insights (optional)
    cold_starts = None
    error_summary = None
    if not skip_logs:
        console.print("  📋 Analyzing CloudWatch Logs...")
        logs_collector = LogsInsightsCollector()
        log_groups = logs_collector.list_lambda_log_groups()
        if log_groups:
            cold_starts = logs_collector.get_cold_start_analysis(log_groups, date_range)
            error_summary = logs_collector.get_error_summary(log_groups, date_range)

    # --- Analyze Data ---
    console.print("\n[bold]Phase 2: Analyzing data...[/bold]")

    cost_analyzer = CostAnalyzer()
    cost_trends = cost_analyzer.analyze_trends(cost_by_service)
    cost_anomalies = cost_analyzer.detect_anomalies(cost_by_service)
    savings = cost_analyzer.generate_savings_suggestions(lambda_report)

    perf_analyzer = PerformanceAnalyzer()
    perf_summary = perf_analyzer.analyze_lambda_performance(lambda_report)
    bottlenecks = perf_analyzer.identify_bottlenecks(lambda_report, xray_services)

    health_analyzer = HealthAnalyzer()
    health_score = health_analyzer.compute_health_score(
        lambda_report, cost_trends, bottlenecks, alarms_df
    )

    # --- Print Summary ---
    _print_summary(health_score, cost_trends, perf_summary)

    # --- Generate Report ---
    console.print("\n[bold]Phase 3: Generating report...[/bold]")

    reporter = XlsxReporter()

    # Summary sheet
    reporter.add_summary_sheet(health_score, cost_trends, perf_summary, date_range.label)

    # Cost sheets
    reporter.add_cost_chart(cost_by_service)
    if not cost_by_tag.empty:
        reporter.add_dataframe_sheet(cost_by_tag, "💰 Cost by Tag", "Cost Breakdown by Tag")
    if not cost_anomalies.empty:
        reporter.add_dataframe_sheet(cost_anomalies, "⚠️ Cost Anomalies", "Detected Cost Anomalies")
    if savings:
        import pandas as pd
        reporter.add_dataframe_sheet(
            pd.DataFrame(savings), "💡 Savings", "Cost Optimization Suggestions"
        )

    # Lambda sheets
    if not lambda_report.empty:
        reporter.add_dataframe_sheet(lambda_report, "⚡ Lambda Functions", "Lambda Performance Report")

    # Alarms
    if not alarms_df.empty:
        reporter.add_dataframe_sheet(alarms_df, "🔔 Alarms", "CloudWatch Alarms")

    # X-Ray
    if xray_traces is not None and not xray_traces.empty:
        reporter.add_dataframe_sheet(xray_traces, "🔍 Traces", "X-Ray Trace Summary")
    if xray_services:
        import pandas as pd
        reporter.add_dataframe_sheet(
            pd.DataFrame(xray_services), "🗺️ Service Map", "X-Ray Service Graph"
        )

    # Logs
    if cold_starts is not None and not cold_starts.empty:
        reporter.add_dataframe_sheet(cold_starts, "❄️ Cold Starts", "Lambda Cold Start Analysis")
    if error_summary is not None and not error_summary.empty:
        reporter.add_dataframe_sheet(error_summary, "🐛 Errors", "Error Summary")

    # Bottlenecks
    if bottlenecks:
        import pandas as pd
        reporter.add_dataframe_sheet(
            pd.DataFrame(bottlenecks), "🚧 Bottlenecks", "Performance Bottlenecks"
        )

    # Save
    filepath = reporter.save(output)
    console.print(f"\n✅ [bold green]Report saved to:[/bold green] {filepath}")


@cli.command()
@click.option("--months", "-m", default=settings.REPORT_MONTHS, type=int, help="Number of months to analyze")
def costs(months: int):
    """Quick cost summary without generating a full report."""
    date_range = get_date_range(months)
    console.print(f"📅 Period: {date_range.label}\n")

    cost_collector = CostExplorerCollector()
    cost_df = cost_collector.get_cost_by_service(date_range)

    if cost_df.empty:
        console.print("[yellow]No cost data found.[/yellow]")
        return

    analyzer = CostAnalyzer()
    trends = analyzer.analyze_trends(cost_df)

    # Print table
    table = Table(title="Top AWS Services by Cost")
    table.add_column("Service", style="cyan")
    table.add_column("Cost (USD)", justify="right", style="green")
    table.add_column("% of Total", justify="right")

    for svc in trends.get("top_services", []):
        table.add_row(
            svc["Service"],
            f"${svc['Cost_USD']:,.2f}",
            f"{svc['Percentage_%']}%",
        )

    console.print(table)
    console.print(f"\n[bold]Total: ${trends['total_cost']:,.2f}[/bold]")
    console.print(f"Monthly Average: ${trends['avg_monthly_cost']:,.2f}")


@cli.command()
def health():
    """Quick health check of Lambda functions."""
    date_range = get_date_range(1)  # Last month only for quick check
    console.print(f"📅 Checking last month: {date_range.label}\n")

    lambda_collector = LambdaCollector()
    functions_df = lambda_collector.list_functions()

    if functions_df.empty:
        console.print("[yellow]No Lambda functions found.[/yellow]")
        return

    table = Table(title="Lambda Functions")
    table.add_column("Function", style="cyan")
    table.add_column("Runtime", style="magenta")
    table.add_column("Memory (MB)", justify="right")
    table.add_column("Timeout (s)", justify="right")
    table.add_column("Architecture")

    for _, row in functions_df.iterrows():
        table.add_row(
            row["FunctionName"],
            row["Runtime"],
            str(row["MemorySize_MB"]),
            str(row["Timeout_s"]),
            row["Architecture"],
        )

    console.print(table)
    console.print(f"\nTotal: {len(functions_df)} functions")


def _print_summary(health_score: dict, cost_trends: dict, perf_summary: dict):
    """Print a rich summary to the console."""
    score = health_score.get("total_score", 0)
    grade = health_score.get("grade", "N/A")

    # Color based on grade
    color = {
        "A": "green", "B": "blue", "C": "yellow", "D": "orange1", "F": "red"
    }.get(grade, "white")

    console.print(Panel(
        f"[bold {color}]Health Score: {score}/100 ({grade})[/bold {color}]\n\n"
        + "\n".join(
            f"  {dim}: {val}/25" for dim, val in health_score.get("dimensions", {}).items()
        ),
        title="📊 Health Assessment",
        border_style=color,
    ))

    if cost_trends.get("status") == "ok":
        console.print(f"\n💰 Total Cost: [bold]${cost_trends['total_cost']:,.2f}[/bold]")

    if perf_summary.get("status") == "ok":
        console.print(f"⚡ Functions: {perf_summary['total_functions']} | "
                      f"Invocations: {perf_summary['total_invocations']:,} | "
                      f"Error Rate: {perf_summary['overall_error_rate_%']}%")


def main():
    """Entry point for the CLI."""
    try:
        cli()
    except KeyboardInterrupt:
        console.print("\n[yellow]Interrupted by user.[/yellow]")
        sys.exit(130)
    except Exception as e:
        logger.error(f"Unexpected error: {e}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
