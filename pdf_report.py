import os
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Image,
    PageBreak,
    HRFlowable
)
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib import colors


def generate_pdf(
    client_name,
    report_df,
    insights_df,
    image_path,
    output_path,
    shap_folder=None,
    client_folder=None
):

    doc      = SimpleDocTemplate(output_path)
    styles   = getSampleStyleSheet()
    elements = []

    # --------------------------------------------------
    # TITLE
    # --------------------------------------------------
    elements.append(
        Paragraph(f"Smart Business Report - {client_name}", styles['Title'])
    )
    elements.append(Spacer(1, 12))

    # --------------------------------------------------
    # SUMMARY REPORT
    # --------------------------------------------------
    elements.append(Paragraph("Summary Report", styles['Heading2']))
    elements.append(Spacer(1, 10))

    for _, row in report_df.iterrows():

        text = (
            f"{row['Product']}: "
            f"Growth {row['Growth_%']}%, "
            f"Demand {row['Demand_Level']}, "
            f"Decision: {row['Decision']}, "
            f"Risk: {row['Risk_Level']}"
        )

        elements.append(Paragraph(text, styles['Normal']))
        elements.append(Spacer(1, 8))

    elements.append(Spacer(1, 12))

    # --------------------------------------------------
    # AI INSIGHTS
    # --------------------------------------------------
    elements.append(Paragraph("AI Insights", styles['Heading2']))
    elements.append(Spacer(1, 10))

    for _, row in insights_df.iterrows():
        elements.append(Paragraph(row['Insight'], styles['Normal']))
        elements.append(Spacer(1, 8))

    elements.append(Spacer(1, 15))

    # --------------------------------------------------
    # FORECAST CHARTS
    # --------------------------------------------------
    elements.append(Paragraph("Sales Forecast Charts", styles['Heading2']))
    elements.append(Spacer(1, 10))

    # Combined overview chart — look in client charts folder first
    if client_folder:
        client_overview = os.path.join(client_folder, "charts", "forecast_overview.png")
        if os.path.exists(client_overview):
            image_path = client_overview
    # Fall back to root forecast.png

    if os.path.exists(image_path):
        elements.append(
            Paragraph("Overview — All Products", styles['Heading3'])
        )
        elements.append(Spacer(1, 6))
        elements.append(Image(image_path, width=480, height=320))
        elements.append(Spacer(1, 15))

    # Individual chart per product
    elements.append(
        Paragraph("Individual Product Charts", styles['Heading3'])
    )
    elements.append(Spacer(1, 8))

    for _, row in report_df.iterrows():

        product    = row['Product']

        # Look in client charts folder first, fall back to root
        chart_path = None
        if client_folder:
            client_chart = os.path.join(client_folder, "charts", f"forecast_{product}.png")
            if os.path.exists(client_chart):
                chart_path = client_chart
        if not chart_path:
            root_chart = f"forecast_{product}.png"
            if os.path.exists(root_chart):
                chart_path = root_chart

        if chart_path and os.path.exists(chart_path):

            elements.append(PageBreak())

            elements.append(
                Paragraph(f"{product} — Forecast Detail", styles['Heading2'])
            )
            elements.append(Spacer(1, 6))
            elements.append(Image(chart_path, width=480, height=200))
            elements.append(Spacer(1, 10))

            # Key metrics under the chart
            elements.append(
                Paragraph(
                    f"Predicted Demand: {row['Predicted_Demand']}  |  "
                    f"Growth: {row['Growth_%']}%  |  "
                    f"Confidence: {row['Confidence_Score']}  |  "
                    f"Decision: {row['Decision']}",
                    styles['Normal']
                )
            )
            elements.append(Spacer(1, 6))
            elements.append(
                Paragraph(
                    f"Profit: {row['Profit']}  |  "
                    f"Margin: {row['Profit_Margin_%']}%  |  "
                    f"Risk: {row['Risk_Level']}  |  "
                    f"Optimal Price: {row['Optimal_Price']}",
                    styles['Normal']
                )
            )
            elements.append(Spacer(1, 10))

    elements.append(Spacer(1, 15))

    # --------------------------------------------------
    # PRICE ELASTICITY SECTION
    # --------------------------------------------------
    if 'Price_Elasticity' in report_df.columns:

        elements.append(PageBreak())
        elements.append(
            Paragraph("Price Elasticity Analysis", styles['Heading1'])
        )
        elements.append(Spacer(1, 10))

        elements.append(
            Paragraph(
                "Price elasticity is calculated from your actual historical "
                "price and sales data using log-log regression — not a guess.",
                styles['Normal']
            )
        )
        elements.append(Spacer(1, 8))

        elements.append(
            Paragraph("How to read elasticity values:", styles['Heading3'])
        )
        elements.append(Spacer(1, 6))

        guide = [
            "0.0 to -0.5  →  Inelastic (essentials). Price increases have little effect.",
            "-0.5 to -1.0  →  Moderately elastic. Noticeable but manageable impact.",
            "-1.0 to -2.0  →  Elastic (competitive). 10% price rise causes >10% demand drop.",
            "Below -2.0  →  Highly elastic (luxury). Very sensitive to price changes.",
        ]

        for line in guide:
            elements.append(Paragraph(line, styles['Normal']))
            elements.append(Spacer(1, 4))

        elements.append(Spacer(1, 15))

        for _, row in report_df.iterrows():

            e    = float(row['Price_Elasticity'])
            diff = round(float(row['Optimal_Price']) - float(row['Current_Price']), 2)

            if e > -0.5:
                label = "Inelastic — safe to raise price"
            elif e > -1.0:
                label = "Moderately Elastic — raise carefully"
            elif e > -2.0:
                label = "Elastic — competitive market"
            else:
                label = "Highly Elastic — very price sensitive"

            if diff > 0:
                action = f"Raise price by {diff} → {row['Optimal_Price']}"
            elif diff < 0:
                action = f"Lower price by {abs(diff)} → {row['Optimal_Price']}"
            else:
                action = f"Keep price at {row['Current_Price']}"

            elements.append(
                Paragraph(f"Product: {row['Product']}", styles['Heading2'])
            )
            elements.append(Spacer(1, 4))
            elements.append(
                Paragraph(
                    f"Elasticity: {row['Price_Elasticity']}  |  {label}",
                    styles['Normal']
                )
            )
            elements.append(Spacer(1, 4))
            elements.append(
                Paragraph(
                    f"Current Price: {row['Current_Price']}  |  "
                    f"Optimal: {row['Optimal_Price']}  |  "
                    f"Expected Profit: {row['Expected_Profit_Optimized']}",
                    styles['Normal']
                )
            )
            elements.append(Spacer(1, 4))
            elements.append(
                Paragraph(f"Recommendation: {action}", styles['Normal'])
            )
            elements.append(Spacer(1, 15))

    # --------------------------------------------------
    # ALL PRODUCT CHARTS SECTION
    # --------------------------------------------------
    elements.append(PageBreak())
    elements.append(
        Paragraph("Product Forecast Charts", styles['Heading1'])
    )
    elements.append(Spacer(1, 10))
    elements.append(
        Paragraph(
            "7-day demand forecast for each product. "
            "Blue line = actual sales history. "
            "Orange dashed line = AI forecast. "
            "Shaded area = prediction interval (P10-P90).",
            styles['Normal']
        )
    )
    elements.append(Spacer(1, 15))

    for _, row in report_df.iterrows():
        product = row['Product']

        # Look in client charts folder first
        chart_path = None
        if client_folder:
            client_chart = os.path.join(client_folder, "charts", f"forecast_{product}.png")
            if os.path.exists(client_chart):
                chart_path = client_chart
        if not chart_path:
            root_chart = f"forecast_{product}.png"
            if os.path.exists(root_chart):
                chart_path = root_chart

        if chart_path:
            elements.append(
                Paragraph(f"{product}", styles['Heading2'])
            )
            elements.append(Spacer(1, 4))
            elements.append(Image(chart_path, width=480, height=200))
            elements.append(Spacer(1, 6))

            # Key metrics under each chart
            try:
                elements.append(
                    Paragraph(
                        f"Predicted Demand: {row.get('Predicted_Demand', 'N/A')}  |  "
                        f"Growth: {row.get('Growth_%', 'N/A')}%  |  "
                        f"MAPE: {row.get('MAPE_%', 'N/A')}%  |  "
                        f"Grade: {row.get('Backtest_Grade', row.get('Grade', 'N/A'))}  |  "
                        f"Decision: {row.get('Decision', 'N/A')}",
                        styles['Normal']
                    )
                )
            except Exception:
                pass
            elements.append(Spacer(1, 4))

            try:
                elements.append(
                    Paragraph(
                        f"Profit: {row.get('Profit', 'N/A')}  |  "
                        f"Margin: {row.get('Profit_Margin_%', 'N/A')}%  |  "
                        f"Risk: {row.get('Risk_Level', 'N/A')}  |  "
                        f"Optimal Price: {row.get('Optimal_Price', 'N/A')}",
                        styles['Normal']
                    )
                )
            except Exception:
                pass
            elements.append(Spacer(1, 16))
            elements.append(HRFlowable(
                width="100%", thickness=0.5, color=colors.lightgrey
            ))
            elements.append(Spacer(1, 12))

    # --------------------------------------------------
    # SHAP PLOTS (one section per product)
    # --------------------------------------------------
    if shap_folder and os.path.isdir(shap_folder):

        elements.append(PageBreak())
        elements.append(
            Paragraph("SHAP Feature Explanations", styles['Heading1'])
        )
        elements.append(Spacer(1, 12))

        elements.append(
            Paragraph(
                "SHAP (SHapley Additive Explanations) shows why the model "
                "made each prediction — which features pushed demand up or "
                "down and by how much.",
                styles['Normal']
            )
        )
        elements.append(Spacer(1, 15))

        products = report_df['Product'].tolist()

        for product in products:

            bar_path  = os.path.join(shap_folder, f"{product}_shap_bar.png")
            bee_path  = os.path.join(shap_folder, f"{product}_shap_beeswarm.png")
            wfall_path = os.path.join(shap_folder, f"{product}_shap_waterfall.png")

            elements.append(Paragraph(product, styles['Heading2']))
            elements.append(Spacer(1, 8))

            # Top drivers text from report
            product_row = report_df[report_df['Product'] == product]
            if not product_row.empty:
                drivers_text = product_row.iloc[0]['Top_Drivers']
                elements.append(Paragraph(drivers_text, styles['Normal']))
                elements.append(Spacer(1, 10))

            # Bar chart
            if os.path.exists(bar_path):
                elements.append(
                    Paragraph("Feature Importance (SHAP Bar)", styles['Heading3'])
                )
                elements.append(
                    Paragraph(
                        "Shows which features had the highest overall "
                        "impact on predictions across all data points.",
                        styles['Normal']
                    )
                )
                elements.append(Spacer(1, 6))
                elements.append(Image(bar_path, width=450, height=240))
                elements.append(Spacer(1, 12))

            # Beeswarm chart
            if os.path.exists(bee_path):
                elements.append(
                    Paragraph(
                        "Feature Impact Direction (Beeswarm)",
                        styles['Heading3']
                    )
                )
                elements.append(
                    Paragraph(
                        "Each dot is one day. Red = high feature value, "
                        "Blue = low. Right = pushed demand UP, "
                        "Left = pushed demand DOWN.",
                        styles['Normal']
                    )
                )
                elements.append(Spacer(1, 6))
                elements.append(Image(bee_path, width=450, height=240))
                elements.append(Spacer(1, 12))

            # Waterfall chart
            if os.path.exists(wfall_path):
                elements.append(
                    Paragraph(
                        "Latest Prediction Breakdown (Waterfall)",
                        styles['Heading3']
                    )
                )
                elements.append(
                    Paragraph(
                        "Shows exactly why the most recent prediction "
                        "was made — each feature's exact contribution "
                        "in units of demand.",
                        styles['Normal']
                    )
                )
                elements.append(Spacer(1, 6))
                elements.append(Image(wfall_path, width=450, height=240))
                elements.append(Spacer(1, 16))

            elements.append(HRFlowable(
                width="100%", thickness=0.5, color=colors.lightgrey
            ))
            elements.append(Spacer(1, 12))

    doc.build(elements)