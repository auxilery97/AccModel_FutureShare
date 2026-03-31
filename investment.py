import pandas as pd
import numpy as np


class Investment:
    def __init__(self, id, value, r_b, investment_date, beta,
                 duration=10, call_date=None, entry_discount=0):
        self.id = id
        self.initial_value = float(value)
        self.r_b = float(r_b)
        self.investment_date = pd.to_datetime(investment_date)
        self.beta = beta
        self.oblig = self.initial_value
        self.net_ev_entry = 0.0
        self.is_active = False
        self.payout_cumulative = 0.0

        # NEU: Individueller Rabatt
        self.entry_discount = float(entry_discount)

        try:
            self.duration = int(duration)
        except:
            self.duration = 10

        self.maturity_date = self.investment_date + pd.DateOffset(years=self.duration)
        self.call_date = pd.to_datetime(call_date) if call_date else None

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
        # Wenn der Investor tot ist (Totalverlust oder Cap erreicht), machen wir nichts mehr.
        if not self.is_active: return

        remaining_cap_room = max(0.0, self.cap_amount - self.payout_cumulative)

        # 1. Performance
        floor = 100_000
        current_net_ev = current_gross_ev - total_oblig_prev
        denom = max(self.net_ev_entry, floor)
        perf_factor = (current_net_ev - self.net_ev_entry) / denom

        # 2. Zinsberechnung (Ihre 4-Fälle-Logik)

        # Fallunterscheidung für die Basis:
        # Nur wenn wir noch "am Leben" sind (oblig > 0) UND es bergauf geht,
        # nutzen wir den Initial Value als Turbo.
        if perf_factor > 0 and self.oblig < self.initial_value:
            calc_base = self.initial_value
        else:
            calc_base = self.oblig

        interest_base = calc_base * self.r_b
        interest_perf = calc_base * self.beta * perf_factor

        waiver_quote = self.calculate_waiver_quote(r_max)
        interest_waiver = 0.0
        if perf_factor > 0:
            interest_waiver = calc_base * self.beta * waiver_quote * perf_factor

        total_interest = interest_base + interest_perf + interest_waiver

        # Neue Schuld berechnen (kann sinken!)
        temp_oblig_raw = max(self.oblig + total_interest, 0.0)
        temp_oblig = min(temp_oblig_raw, remaining_cap_room)

        # 3. Payout
        is_mature = period_date >= self.maturity_date
        is_called = (self.call_date is not None) and (period_date == self.call_date)
        actual_payout = 0.0

        if is_called:
            actual_payout = remaining_cap_room
        elif is_mature:
            actual_payout = min(temp_oblig, payout_budget)

        # 4. Abschluss & DEATH LINE CHECK
        new_oblig = temp_oblig - actual_payout

        # Check A: Cap voll? -> Raus.
        if (self.payout_cumulative + actual_payout) >= (self.cap_amount - 0.01):
            new_oblig = 0.0
            self.is_active = False  # Erfolgreicher Exit

        # Check B: Vorzeitiger Call? -> Raus.
        if is_called:
            new_oblig = 0.0
            self.is_active = False  # Erfolgreicher Exit

        # Check C: TOTALVERLUST? -> Raus!
        # Wenn die Schuld auf 0 sinkt (durch Verluste), ist der Investor erledigt.
        # Er kann nicht wiederkommen.
        if new_oblig <= 1e-2:  # Toleranzschwelle (1 Cent)
            new_oblig = 0.0
            self.is_active = False  # Totalverlust (oder Restauszahlung war final)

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
            'Cap_Amount': self.cap_amount,
            'Status': 'Active' if self.is_active else 'Exited/Lost'
        }

        self.history.append(record)