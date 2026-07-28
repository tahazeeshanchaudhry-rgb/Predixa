import pandas as pd
import holidays


# ==========================
# SUPPORTED COUNTRIES
# ==========================
SUPPORTED_COUNTRIES = {
    "PK": "Pakistan",
    "US": "United States",
    "GB": "United Kingdom",
    "IN": "India",
    "AE": "UAE",
    "SA": "Saudi Arabia",
    "DE": "Germany",
    "FR": "France",
    "CA": "Canada",
    "AU": "Australia",
}


def get_country_code():
    """
    Ask the user which country's holidays to use.
    Returns a 2-letter country code string.
    """
    print("\n🗓️  Public Holidays Setup")
    print("   Available countries:")

    for code, name in SUPPORTED_COUNTRIES.items():
        print(f"     {code} → {name}")

    while True:

        code = input(
            "\n   Enter country code (e.g. PK): "
        ).strip().upper()

        if code in SUPPORTED_COUNTRIES:
            print(f"   ✅ Using holidays for: {SUPPORTED_COUNTRIES[code]}")
            return code

        print(f"   ⚠️  '{code}' not supported. Try again.")


def build_holiday_features(dates, country_code):
    """
    Given a DatetimeIndex/Series of dates and a country code,
    returns a DataFrame with holiday-related columns aligned to those dates.

    Columns added:
        is_holiday          → 1 if the date is a public holiday
        days_to_holiday     → days until the next holiday (capped at 30)
        days_after_holiday  → days since the last holiday (capped at 30)
        holiday_name        → name of the holiday (empty string if none)
    """
    dates = pd.to_datetime(dates)
    years = dates.dt.year.unique().tolist()

    # Build holiday set for all years in the data
    try:
        country_holidays = holidays.country_holidays(
            country_code,
            years=years
        )
    except Exception:
        print(f"⚠️  Could not load holidays for '{country_code}'. Skipping holiday features.")
        df_h = pd.DataFrame(index=range(len(dates)))
        df_h['is_holiday']         = 0
        df_h['days_to_holiday']    = 30
        df_h['days_after_holiday'] = 30
        df_h['holiday_name']       = ""
        return df_h

    holiday_dates = pd.to_datetime(sorted(country_holidays.keys()))

    is_holiday         = []
    days_to_holiday    = []
    days_after_holiday = []
    holiday_name       = []

    for d in dates:

        # Is it a holiday?
        d_date = d.date()
        is_hol = 1 if d_date in country_holidays else 0
        is_holiday.append(is_hol)

        # Name
        holiday_name.append(
            country_holidays.get(d_date, "")
        )

        # Days to next holiday
        future = holiday_dates[holiday_dates > d]
        if len(future) > 0:
            days_to = (future[0] - d).days
        else:
            days_to = 30
        days_to_holiday.append(min(days_to, 30))

        # Days since last holiday
        past = holiday_dates[holiday_dates < d]
        if len(past) > 0:
            days_after = (d - past[-1]).days
        else:
            days_after = 30
        days_after_holiday.append(min(days_after, 30))

    df_h = pd.DataFrame({
        'is_holiday':         is_holiday,
        'days_to_holiday':    days_to_holiday,
        'days_after_holiday': days_after_holiday,
        'holiday_name':       holiday_name,
    })

    n_holidays = sum(is_holiday)
    print(f"   📅 Found {n_holidays} holiday days in your date range.")

    return df_h
