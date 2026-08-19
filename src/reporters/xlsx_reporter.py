"""Excel (.xlsx) report generator with professional formatting."""

from datetime import datetime
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, PieChart, Reference
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils.dataframe import dataframe_to_rows

from config.settings import settings
from src.utils.logger import setup_logger

logger = setup_logger(__name__)


class XlsxReporter:
    """Generates professional Excel reports with charts and formatting."""

    def __init__(self):
        self.wb = Workbook()
        self.wb.remove(self.wb.active)  # Remove default sheet

        # Styles
        self.header_font = Font(name="Calibri", bold=True, color="FFFFFF", size=11)
        self.header_fill = PatternFill(start_color=settings.XLSX_HEADER_COLOR, end_color=settings.XLSX_HEADER_COLOR, fill_type="solid")
        self.accent_fill = PatternFill(start_color=settings.XLSX_ACCENT_COLOR, end_color=settings.XLSX_ACCENT_COLOR, fill_type="solid")
        self.warning_fill = PatternFill(start_color=settings.XLSX_WARNING_COLOR, end_color=settings.XLSX_WARNING_COLOR, fill_type="solid")
        self.danger_fill = PatternFill(start_color=settings.XLSX_DANGER_COLOR, end_color=settings.XLSX_DANGER_COLOR, fill_type="solid")
        self.success_fill = PatternFill(start_color=settings.XLSX_SUCCESS_COLOR, end_color=settings.XLSX_SUCCESS_COLOR, fill_type="solid")
        self.title_font = Font(name="Calibri", bold=True, size=14, color=settings.XLSX_HEADER_COLOR)
        self.subtitle_font = Font(name="Calibri", bold=True, size=11, color=settings.XLSX_ACCENT_COLOR)
        self.thin_border = Border(
            left=Side(style="thin"),
            right=Side(style="thin"),
            top=Side(style="thin"),
            bottom=Side(style="thin"),
        )

    def add_summary_sheet(
        self,
        health_score: dict,
        cost_trends: dict,
        perf_summary: dict,
        date_label: str,
    ) -> None:
        """Add an executive summary sheet with health score and key metrics.
        
        Args:
            health_score: Dictionary from HealthAnalyzer.compute_health_score().
            cost_trends: Dictionary from CostAnalyzer.analyze_trends().
            perf_summary: Dictionary from PerformanceAnalyzer.analyze_lambda_performance().
            date_label: Human-readable label for the report period.
        """
        ws = self.wb.create_sheet("📊 Summary")

        # Title
        ws.merge_cells("A1:F1")
        ws["A1"] = "AWS Observability Report"
        ws["A1"].font = self.title_font
        ws["A2"] = f"Period: {date_label}"
        ws["A2"].font = self.subtitle_font
        ws["A3"] = f"Generated: {datetime.now().strftime('%d/%m/%Y %H:%M')}"

        # Health Score Card
        row = 5
        ws.merge_cells(f"A{row}:B{row}")
        ws[f"A{row}"] = "HEALTH SCORE"
        ws[f"A{row}"].font = Font(bold=True, size=12)

        row += 1
        score = health_score.get("total_score", 0)
        grade = health_score.get("grade", "N/A")
        ws[f"A{row}"] = f"{score}/100 ({grade})"
        ws[f"A{row}"].font = Font(size=20, bold=True)

        # Dimension breakdown
        row += 2
        dimensions = health_score.get("dimensions", {})
        for dim, dim_score in dimensions.items():
            ws[f"A{row}"] = dim.replace("_", " ")
            ws[f"B{row}"] = f"{dim_score}/25"
            ws[f"B{row}"].font = Font(bold=True)
            row += 1

        # Key Stats
        row += 1
        ws[f"A{row}"] = "KEY METRICS"
        ws[f"A{row}"].font = Font(bold=True, size=12)
        row += 1

        key_metrics = [
            ("Total Cost (Period)", f"${cost_trends.get('total_cost', 0):,.2f}"),
            ("Avg Monthly Cost", f"${cost_trends.get('avg_monthly_cost', 0):,.2f}"),
            ("Total Lambda Functions", perf_summary.get("total_functions", "N/A")),
            ("Total Invocations", f"{perf_summary.get('total_invocations', 0):,}"),
            ("Overall Error Rate", f"{perf_summary.get('overall_error_rate_%', 0)}%"),
        ]

        for label, value in key_metrics:
            ws[f"A{row}"] = label
            ws[f"B{row}"] = str(value)
            ws[f"B{row}"].font = Font(bold=True)
            row += 1

        # Auto-size columns
        ws.column_dimensions["A"].width = 25
        ws.column_dimensions["B"].width = 20

    def add_dataframe_sheet(
        self,
        df: pd.DataFrame,
        sheet_name: str,
        title: str | None = None,
    ) -> None:
        """Add a DataFrame as a formatted sheet with headers and borders.
        
        Args:
            df: DataFrame to write.
            sheet_name: Name of the worksheet.
            title: Optional title displayed above the data.
        """
        if df.empty:
            logger.warning(f"Skipping empty sheet: {sheet_name}")
            return

        ws = self.wb.create_sheet(sheet_name)
        start_row = 1

        # Optional title
        if title:
            ws.merge_cells(f"A1:{chr(64 + len(df.columns))}1")
            ws["A1"] = title
            ws["A1"].font = self.title_font
            start_row = 3

        # Write DataFrame
        for r_idx, row in enumerate(dataframe_to_rows(df, index=False, header=True), start=start_row):
            for c_idx, value in enumerate(row, start=1):
                cell = ws.cell(row=r_idx, column=c_idx, value=value)
                cell.border = self.thin_border
                cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

                if r_idx == start_row:  # Header row
                    cell.font = self.header_font
                    cell.fill = self.header_fill

        # Auto-size columns (approximate)
        for col_idx, col_name in enumerate(df.columns, start=1):
            max_len = max(
                len(str(col_name)),
                df[col_name].astype(str).str.len().max() if len(df) > 0 else 0,
            )
            ws.column_dimensions[chr(64 + col_idx) if col_idx <= 26 else "A"].width = min(max_len + 4, 40)

    def add_cost_chart(
        self,
        cost_df: pd.DataFrame,
    ) -> None:
        """Add a cost analysis sheet with bar and pie charts.
        
        Args:
            cost_df: DataFrame from CostExplorerCollector.get_cost_by_service().
        """
        if cost_df.empty:
            return

        # Add data sheet
        self.add_dataframe_sheet(cost_df, "💰 Cost Data", "Cost Breakdown by Service")
        ws = self.wb["💰 Cost Data"]

        # Monthly cost bar chart
        monthly = (
            cost_df.groupby(cost_df["Period"].dt.strftime("%Y-%m"))["Cost_USD"]
            .sum()
            .reset_index()
        )
        monthly.columns = ["Month", "Cost_USD"]

        chart_start = len(cost_df) + 6
        ws.cell(row=chart_start, column=1, value="Monthly Summary")
        for i, (_, row) in enumerate(monthly.iterrows(), start=chart_start + 1):
            ws.cell(row=i, column=1, value=row["Month"])
            ws.cell(row=i, column=2, value=row["Cost_USD"])

        if len(monthly) > 0:
            chart = BarChart()
            chart.title = "Monthly AWS Cost (USD)"
            chart.y_axis.title = "Cost (USD)"
            chart.x_axis.title = "Month"
            chart.style = 10
            data = Reference(ws, min_col=2, min_row=chart_start, max_row=chart_start + len(monthly))
            cats = Reference(ws, min_col=1, min_row=chart_start + 1, max_row=chart_start + len(monthly))
            chart.add_data(data, titles_from_data=True)
            chart.set_categories(cats)
            chart.shape = 4
            ws.add_chart(chart, f"D{chart_start}")

    def save(self, filename: str | None = None) -> Path:
        """Save the workbook to disk.
        
        Args:
            filename: Optional custom filename. Auto-generates with timestamp if None.
        
        Returns:
            Path to the saved file.
        """
        output_dir = Path(settings.REPORT_OUTPUT_DIR)
        output_dir.mkdir(parents=True, exist_ok=True)

        if filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"aws_observability_report_{timestamp}.xlsx"

        filepath = output_dir / filename
        self.wb.save(str(filepath))
        logger.info(f"Report saved to: {filepath}")
        return filepath
