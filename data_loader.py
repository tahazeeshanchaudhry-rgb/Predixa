import logging
import pandas as pd

log = logging.getLogger(__name__)


def load_data(file_path):

    if file_path.endswith(".csv"):
        df = pd.read_csv(file_path)

    elif file_path.endswith(".xlsx"):
        df = pd.read_excel(file_path)

    else:
        raise ValueError("Use CSV or Excel file")

    df['Date'] = pd.to_datetime(df['Date'])
    df = df.sort_values('Date')
    df.set_index('Date', inplace=True)

    missing_report = {}

    for col in df.columns:

        missing_pct = df[col].isna().mean() * 100
        missing_report[col] = round(missing_pct, 2)

        if missing_pct > 20:
            log.warning(f"{col} has {missing_pct:.2f}% missing values")

    log.info(f"Missing Value Report: {missing_report}")

    df = df.interpolate(method='time')
    df.reset_index(inplace=True)

    return df
