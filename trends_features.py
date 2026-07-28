import time
import pandas as pd
from pytrends.request import TrendReq


# ==========================
# GOOGLE TRENDS SETUP
# ==========================

def get_trends_keywords(products):
    """
    Ask the user to enter a Google Trends keyword for each product.
    Returns a dict: { 'ProductA': 'keyword for A', ... }
    """
    print("\n📈  Google Trends Setup")
    print("   For each product, enter a search keyword")
    print("   that reflects customer demand for it.")
    print("   Example: Product is 'milk' → keyword: 'buy milk'\n")

    keyword_map = {}

    for product in products:

        kw = input(
            f"   Keyword for {product} "
            f"(press Enter to skip): "
        ).strip()

        if kw:
            keyword_map[product] = kw
        else:
            print(f"   ⏭️  Skipping trends for {product}")

    return keyword_map


def fetch_trends_for_keyword(keyword, start_date, end_date, geo=""):
    """
    Fetch weekly Google Trends interest for a single keyword
    between start_date and end_date.

    Returns a Series indexed by date with values 0-100,
    or None if the fetch fails.
    """
    try:

        pytrends = TrendReq(hl='en-US', tz=360)

        timeframe = (
            f"{start_date.strftime('%Y-%m-%d')} "
            f"{end_date.strftime('%Y-%m-%d')}"
        )

        pytrends.build_payload(
            [keyword],
            cat=0,
            timeframe=timeframe,
            geo=geo,
            gprop=''
        )

        df = pytrends.interest_over_time()

        if df.empty:
            print(f"   ⚠️  No trends data returned for '{keyword}'")
            return None

        series = df[keyword].rename('trends_interest')
        print(
            f"   ✅ Fetched trends for '{keyword}' "
            f"({len(series)} data points)"
        )

        return series

    except Exception as e:
        print(f"   ⚠️  Trends fetch failed for '{keyword}': {e}")
        return None


def build_trends_features(dates, keyword, geo=""):
    """
    Fetch Google Trends for a keyword and align/interpolate
    to the exact dates in the dataset.

    Returns a DataFrame with columns:
        trends_interest      → raw interest score (0-100)
        trends_rolling_mean  → 4-week rolling average
        trends_lag1          → 1-period lag (captures delayed effect)
    """
    dates      = pd.to_datetime(dates)
    start_date = dates.min()
    end_date   = dates.max()

    print(f"\n   🌐 Fetching Google Trends for: '{keyword}'")

    # Polite delay to avoid rate limiting
    time.sleep(1)

    raw = fetch_trends_for_keyword(keyword, start_date, end_date, geo)

    # Build result aligned to input dates
    df_result = pd.DataFrame({'Date': dates})

    if raw is None:
        # Return zeros — model will learn they carry no signal
        df_result['trends_interest']     = 0
        df_result['trends_rolling_mean'] = 0
        df_result['trends_lag1']         = 0
        return df_result.drop(columns='Date')

    # Reindex trends to daily and interpolate gaps
    raw.index = pd.to_datetime(raw.index)
    raw_daily = raw.reindex(
        pd.date_range(start_date, end_date, freq='D')
    ).interpolate(method='time').fillna(0)

    # Align to our exact dates
    df_result['trends_interest'] = (
        raw_daily.reindex(dates.values).values
    )

    df_result['trends_interest'] = (
        df_result['trends_interest'].fillna(0)
    )

    # Derived features
    df_result['trends_rolling_mean'] = (
        df_result['trends_interest']
        .rolling(4, min_periods=1)
        .mean()
    )

    df_result['trends_lag1'] = (
        df_result['trends_interest'].shift(1).fillna(0)
    )

    return df_result.drop(columns='Date')


def fetch_all_trends(df, keyword_map, geo=""):
    """
    Fetch trends for all products that have a keyword mapping.
    Returns a dict: { 'ProductA': trends_DataFrame, ... }
    """
    trends_data = {}

    for product, keyword in keyword_map.items():

        trends_df = build_trends_features(
            df['Date'], keyword, geo
        )

        trends_data[product] = trends_df
        print(f"   ✅ Trends features ready for {product}")

    return trends_data
