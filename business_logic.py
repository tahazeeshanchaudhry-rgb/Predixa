import math
import logging
import numpy as np
from sklearn.ensemble import IsolationForest

log = logging.getLogger(__name__)


# ==========================
# PRICES / COSTS
# ==========================

def extract_prices_costs(df, products):
    """
    Yellow fix 4: Uses last 30-day average for both price and cost.
    More stable than all-time mean or single last value.
    """

    prices = {}
    costs  = {}
    window = min(30, len(df))

    for product in products:

        price_col = product.replace("Product", "Price")
        cost_col  = product.replace("Product", "Cost")

        prices[product] = df[price_col].iloc[-window:].mean()
        costs[product]  = df[cost_col].iloc[-window:].mean()

    return prices, costs


# ==========================
# DEMAND CLASSIFICATION
# ==========================

def classify_demand(value, series=None):
    """
    Yellow fix 1: Dynamic percentile-based thresholds per product.
    High = above 75th percentile of that product's own history.
    Medium = above 40th percentile.
    Falls back to hardcoded defaults if no series provided.
    """

    if series is not None and len(series) > 10:
        high_threshold   = np.percentile(series, 75)
        medium_threshold = np.percentile(series, 40)
    else:
        high_threshold   = 30
        medium_threshold = 15

    if value > high_threshold:
        return "High"
    elif value > medium_threshold:
        return "Medium"
    return "Low"


# ==========================
# LOG-LOG PRICE ELASTICITY
# ==========================

def estimate_elasticity(price_series, demand_series):
    """
    Estimates price elasticity from historical data using
    log-log regression:  log(Demand) = a + e * log(Price)
    Clamped between -3.0 and -0.1.
    """

    price_series  = np.array(price_series,  dtype=float)
    demand_series = np.array(demand_series, dtype=float)

    mask          = (price_series > 0) & (demand_series > 0)
    price_series  = price_series[mask]
    demand_series = demand_series[mask]

    if len(price_series) < 5:
        log.warning("Not enough data for elasticity estimation. Using default -1.5")
        return -1.5

    log_price  = np.log(price_series)
    log_demand = np.log(demand_series)

    X                = np.column_stack([np.ones(len(log_price)), log_price])
    coeffs, _, _, _  = np.linalg.lstsq(X, log_demand, rcond=None)
    elasticity       = float(np.clip(coeffs[1], -3.0, -0.1))

    log.info(f"Estimated price elasticity: {round(elasticity, 3)}")

    return elasticity


def optimize_price(base_price, cost, predicted_demand, elasticity=-1.5):
    """
    Finds the price that maximises profit using data-driven elasticity.
    new_demand = predicted_demand * (new_price / base_price) ^ elasticity
    """

    best_price  = base_price
    best_profit = -np.inf

    for change in np.linspace(0.8, 1.2, 20):

        new_price       = base_price * change
        adjusted_demand = max(predicted_demand * (change ** elasticity), 0)
        profit          = (new_price - cost) * adjusted_demand

        if profit > best_profit:
            best_profit = profit
            best_price  = new_price

    return round(best_price, 2), round(best_profit, 2)


# ==========================
# ANOMALY DETECTION
# ==========================

def count_anomalies(series):

    iso    = IsolationForest(contamination=min(0.1, 5 / len(series)))
    labels = iso.fit_predict(series.values.reshape(-1, 1))

    return int(np.sum(labels == -1))


# ==========================
# MULTI-RECOMMENDATION
# ==========================

def generate_recommendation(profit, growth, demand, anomalies, confidence, margin):
    """
    Red fix 3: Returns ALL applicable recommendations as a list.
    Every condition is checked independently.
    """

    recs = []

    if confidence < 0.4:
        recs.append("⚠️ Low prediction confidence. Avoid major decisions.")

    if profit < 0:
        recs.append("❌ Product is making losses. Reduce cost or increase price.")

    if margin < 10:
        recs.append("⚠️ Low margin. Optimize cost structure.")

    if demand == "High" and growth > 10:
        recs.append("🚀 Scale aggressively & increase price.")

    if demand == "Low":
        recs.append("📉 Run promotions or discounts.")

    if anomalies > 3:
        recs.append("🔍 Investigate unusual sales patterns.")

    if growth > 20:
        recs.append("📦 Demand surging. Review supply chain capacity.")

    if growth < -20:
        recs.append("🔻 Severe demand drop. Consider product discontinuation.")

    if confidence > 0.7 and margin > 20 and growth > 0:
        recs.append("✅ Strong product. Consider expanding to new markets.")

    if not recs:
        recs.append("✅ Maintain current strategy.")

    return recs


# ==========================
# REORDER QUANTITY
# ==========================

def calculate_reorder(
    predicted_demand,
    current_stock=None,
    lead_time_days=7,
    service_level=0.95
):
    """
    Red fix 4: Calculates reorder quantity based on predicted demand.

    Daily demand     = predicted weekly demand / 7
    Lead time demand = daily demand x lead_time_days
    Safety stock     = daily demand x Z x sqrt(lead_time_days)
    Reorder point    = lead time demand + safety stock
    Order quantity   = reorder point - current stock (if given)
    """

    service_factors = {0.90: 1.28, 0.95: 1.65, 0.99: 2.33}
    z = service_factors.get(service_level, 1.65)

    daily_demand     = predicted_demand / 7
    lead_time_demand = daily_demand * lead_time_days
    safety_stock     = daily_demand * z * math.sqrt(lead_time_days)
    reorder_point    = lead_time_demand + safety_stock

    if current_stock is not None and current_stock >= 0:
        order_qty = max(reorder_point - current_stock, 0)
    else:
        order_qty = reorder_point

    return {
        "Daily_Demand":      round(daily_demand, 2),
        "Lead_Time_Demand":  round(lead_time_demand, 2),
        "Safety_Stock":      round(safety_stock, 2),
        "Reorder_Point":     round(reorder_point, 2),
        "Recommended_Order": round(order_qty, 2),
    }
