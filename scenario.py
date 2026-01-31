import pandas as pd
# Scenario beeinhaltet alle Größen die rein company spezifisch sind
class Scenario:
    def __init__(self, file):
        self.data = self._load_data(file)

    def _load_data(self, path):
        # read in data from xlsx
        df = pd.read_excel(path)

        # all columns to lowercase and sorted by period
        df.columns = [c.lower() for c in df.columns]
        if 'period' in df.columns:
            df['period'] = pd.to_datetime(df['period'])
            df = df.sort_values('period')

        # generate further values
        # 1. HOCF Value (Unternehmenswert, kann negativ sein)
        df['hocf_value'] = df['ocf'] - df['provisions'] - df['ocf_min']

        # 2. HOCF Cash (Ausschüttungspotenzial >= 0)
        df['hocf_cash'] = df['hocf_value'].apply(lambda x: max(x, 0))

        return df

    def get_data_by_period(self, period_date):
        row = self.data[self.data['period'] == period_date]
        return row.iloc[0] if not row.empty else None

    def get_hocf_value_at_entry(self, entry_date):
        # evaluation without wsr (only hocf_value)
        entry_date = pd.to_datetime(entry_date)
        past_data = self.data[self.data['period'] < entry_date]
        if past_data.empty:
            return 0
        return past_data['hocf_value'].sum()

    def get_all_periods(self):
        return self.data['period'].unique()