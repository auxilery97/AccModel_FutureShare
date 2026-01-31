import pandas as pd
import numpy as np


class Investment:
    def __init__(self, id, value, r_b, investment_date, beta, duration=10, call_date=None):
        self.id = id
        self.initial_value = float(value)
        self.r_b = float(r_b)
        self.investment_date = pd.to_datetime(investment_date)
        self.beta = beta
        self.oblig = self.initial_value
        self.net_ev_entry = 0.0
        self.is_active = False
        self.payout_cumulative = 0.0

        # --- FIX: Duration muss int sein ---
        try:
            self.duration = int(duration)
        except:
            self.duration = 10  # Fallback falls Datenmüll

        self.maturity_date = self.investment_date + pd.DateOffset(years=self.duration)

        # Call Date: Optionales Datum für vorzeitigen Buyout
        self.call_date = pd.to_datetime(call_date) if call_date else None

        # Cap Berechnung: Investment * (1/Beta)
        # Schutz vor Division durch Null
        if abs(self.beta) > 1e-9:
            self.cap_amount = self.initial_value * (1.0 / self.beta)
        else:
            self.cap_amount = float('inf')

        self.history = []

    @property
    def panel(self):
        if not self.history:
            return pd.DataFrame()
        return pd.DataFrame(self.history)

    def activate(self, net_ev_at_entry):
        self.net_ev_entry = net_ev_at_entry
        self.is_active = True

    def calculate_waiver_quote(self, r_max):
        if r_max == 0: return 0.0
        quote = 1.0 - (self.r_b / r_max)
        return max(0.0, min(1.0, quote))

    def update(self, period_date, current_gross_ev, total_oblig_prev, r_max, payout_budget):
        if not self.is_active: return

        # --- 0. WICHTIG: Cap-Raum berechnen ---
        # Wie viel darf dieser Investor INSGESAMT noch bekommen?
        remaining_cap_room = max(0.0, self.cap_amount - self.payout_cumulative)

        # --- 1. Performance Berechnung ---
        current_net_ev = current_gross_ev - total_oblig_prev

        # Denominator Logic (Absolutwert gegen Sign-Flip)
        denom = abs(self.net_ev_entry) if abs(self.net_ev_entry) > 1e-9 else 1.0
        perf_factor = (current_net_ev - self.net_ev_entry) / denom

        # --- 2. Zinsberechnung (Recovery Logic) ---

        # Hier wenden wir Ihre Logik an:
        # 1) Perf < 0 & Oblig > Initial -> Base = Oblig (Schrumpfen)
        # 2) Perf < 0 & Oblig < Initial -> Base = Oblig (Weiter schrumpfen)
        # 3) Perf > 0 & Oblig > Initial -> Base = Oblig (Zinseszins Wachstum)
        # 4) Perf > 0 & Oblig < Initial -> Base = Initial ("Turbo" Recovery)

        if perf_factor > 0 and self.oblig < self.initial_value:
            calc_base = self.initial_value
        else:
            calc_base = self.oblig

        interest_base = calc_base * self.r_b
        interest_perf = calc_base * self.beta * perf_factor

        waiver_quote = self.calculate_waiver_quote(r_max)
        interest_waiver = 0.0

        # Asymmetrie-Schutz: Waiver nur bei positiver Performance
        if perf_factor > 0:
            interest_waiver = calc_base * self.beta * waiver_quote * perf_factor

        total_interest = interest_base + interest_perf + interest_waiver

        # Zinsen addieren (kann negativ sein -> Oblig sinkt)
        temp_oblig_raw = max(self.oblig + total_interest, 0.0)

        # --- KORREKTUR: "Phantom-Schulden" verhindern ---
        # Die Schuld darf NIEMALS höher sein als das, was wir maximal noch auszahlen würden.
        temp_oblig = min(temp_oblig_raw, remaining_cap_room)

        # --- 3. Payout Logik ---
        is_mature = period_date >= self.maturity_date
        is_called = (self.call_date is not None) and (period_date == self.call_date)

        actual_payout = 0.0

        if is_called:
            # Bei Call zahlen wir alles was noch in den Cap passt
            actual_payout = remaining_cap_room

        elif is_mature:
            # Payout ist limitiert durch Budget und die (bereits gekappte) Schuld
            actual_payout = min(temp_oblig, payout_budget)

        else:
            actual_payout = 0.0

        # --- 4. Abschluss ---
        new_oblig = temp_oblig - actual_payout

        # Wenn Cap voll ist -> Oblig weg
        if (self.payout_cumulative + actual_payout) >= (self.cap_amount - 0.01):
            new_oblig = 0.0

        if is_called:
            new_oblig = 0.0

        self.payout_cumulative += actual_payout
        self.oblig = new_oblig

        record = {
            'Period': period_date,
            'Investor': self.id,
            'Gross_EV': current_gross_ev,
            'Net_EV': current_net_ev,
            'Perf_Factor': perf_factor,
            'Total_Interest': total_interest,
            'Payout': actual_payout,
            'Cumulative_Payout': self.payout_cumulative,
            'Oblig_End': new_oblig,
            'Is_Mature': is_mature,
            'Is_Called': is_called,
            'Cap_Amount': self.cap_amount
        }

        self.history.append(record)