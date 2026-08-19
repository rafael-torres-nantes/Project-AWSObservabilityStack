"""Analyzer for AWS cost data — trends, anomalies, and optimization suggestions."""

import pandas as pd

from src.utils.logger import setup_logger

logger = setup_logger(__name__)


class CostAnalyzer:
    """Analyzes cost data to identify trends, anomalies, and savings opportunities."""

    def analyze_trends(self, cost_df: pd.DataFrame) -> dict:
        """Analyze cost trends over time.
        
        Args:
            cost_df: DataFrame from CostExplorerCollector.get_cost_by_service().
        
        Returns:
            Dictionary with trend analysis results.
        """
        if cost_df.empty:
            return {"status": "no_data", "trends": []}

        # Monthly totals
        monthly_totals = (
            cost_df.groupby(cost_df["Period"].dt.to_period("M"))["Cost_USD"]
            .sum()
            .reset_index()
        )
        monthly_totals.columns = ["Month", "Total_USD"]
        monthly_totals["Month"] = monthly_totals["Month"].astype(str)

        # Month-over-month change
        monthly_totals["MoM_Change_%"] = (
            monthly_totals["Total_USD"].pct_change() * 100
        ).round(2)

        # Top services by cost
        top_services = (
            cost_df.groupby("Service")["Cost_USD"]
            .sum()
            .sort_values(ascending=False)
            .head(10)
            .reset_index()
        )
        top_services["Percentage_%"] = (
            top_services["Cost_USD"] / top_services["Cost_USD"].sum() * 100
        ).round(2)

        return {
            "status": "ok",
            "total_cost": round(cost_df["Cost_USD"].sum(), 2),
            "monthly_trend": monthly_totals.to_dict(orient="records"),
            "top_services": top_services.to_dict(orient="records"),
            "avg_monthly_cost": round(monthly_totals["Total_USD"].mean(), 2),
        }

    def detect_anomalies(
        self,
        cost_df: pd.DataFrame,
        threshold_std: float = 2.0,
    ) -> pd.DataFrame:
        """Detect cost anomalies using standard deviation threshold.
        
        Args:
            cost_df: DataFrame from CostExplorerCollector.
            threshold_std: Number of standard deviations to consider anomalous.
        
        Returns:
            DataFrame with anomalous services and their deviation details.
        """
        if cost_df.empty:
            return pd.DataFrame()

        anomalies = []
        for service in cost_df["Service"].unique():
            service_data = cost_df[cost_df["Service"] == service]["Cost_USD"]
            mean = service_data.mean()
            std = service_data.std()

            if std == 0 or pd.isna(std):
                continue

            for _, row in cost_df[cost_df["Service"] == service].iterrows():
                z_score = (row["Cost_USD"] - mean) / std
                if abs(z_score) > threshold_std:
                    anomalies.append({
                        "Service": service,
                        "Period": row["Period"],
                        "Cost_USD": row["Cost_USD"],
                        "Mean_USD": round(mean, 2),
                        "StdDev": round(std, 2),
                        "Z_Score": round(z_score, 2),
                        "Type": "SPIKE" if z_score > 0 else "DROP",
                    })

        df = pd.DataFrame(anomalies)
        if not df.empty:
            logger.warning(f"Detected {len(df)} cost anomalies")
        return df

    def generate_savings_suggestions(
        self,
        lambda_df: pd.DataFrame,
    ) -> list[dict]:
        """Generate cost optimization suggestions based on Lambda metrics.
        
        Args:
            lambda_df: DataFrame from LambdaCollector.get_all_functions_report().
        
        Returns:
            List of optimization suggestion dictionaries.
        """
        suggestions = []

        if lambda_df.empty:
            return suggestions

        for _, row in lambda_df.iterrows():
            fn = row["FunctionName"]

            # Over-provisioned memory
            mem_usage = row.get("AvgMemoryUsage_pct", None)
            if mem_usage and mem_usage < 40:
                suggestions.append({
                    "Function": fn,
                    "Type": "MEMORY_OPTIMIZATION",
                    "Severity": "MEDIUM",
                    "Message": f"Memory usage is only {mem_usage:.0f}%. Consider reducing from {row['MemorySize_MB']}MB.",
                    "Estimated_Savings": "10-30%",
                })

            # Very low invocations (candidate for removal)
            invocations = row.get("Invocations_Sum", 0)
            if invocations == 0:
                suggestions.append({
                    "Function": fn,
                    "Type": "UNUSED_FUNCTION",
                    "Severity": "HIGH",
                    "Message": "Zero invocations in the analyzed period. Consider removing.",
                    "Estimated_Savings": "100%",
                })

            # Architecture optimization
            if row.get("Architecture") == "x86_64" and invocations > 1000:
                suggestions.append({
                    "Function": fn,
                    "Type": "ARCHITECTURE",
                    "Severity": "LOW",
                    "Message": "Consider migrating to ARM64 (Graviton2) for ~20% cost savings.",
                    "Estimated_Savings": "~20%",
                })

        logger.info(f"Generated {len(suggestions)} optimization suggestions")
        return suggestions
