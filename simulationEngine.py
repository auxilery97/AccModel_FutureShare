import pandas as pd
import numpy as np


class SimulationEngine:
    def __init__(self, scenario, investments_capital, investments_labour,
                 payout_ratio_capital, payout_ratio_labour, rmax,
                 initial_sweat_equity=0):
        self.scenario = scenario
        self.investments_capital = investments_capital
        self.investments_labour = investments_labour
        self.payout_ratio_capital = payout_ratio_capital
        self.payout_ratio_labour = payout_ratio_labour
        self.rmax = rmax
        self.initial_sweat_equity = initial_sweat_equity

        # Speicher für Charity History
        self.charity_history = []
        self.charity_pool = 0.0

    def run(self):
        periods = self.scenario.get_all_periods()

        # 1. Initialisierung der kumulativen Speicher (Stocks)
        cumulative_wsr = self.initial_sweat_equity
        cumulative_capital = 0.0
        cumulative_hocf = 0.0

        for period in periods:
            # --- A. Daten für die aktuelle Periode holen ---
            scenario_data = self.scenario.get_data_by_period(period)
            if scenario_data is None: continue

            current_hocf_value = scenario_data['hocf_value']
            current_hocf_cash = scenario_data['hocf_cash']

            # --- B. Kumulationen aktualisieren ---
            cumulative_hocf += current_hocf_value

            # WSR Zuflüsse
            wsr_df = pd.DataFrame(
                [(inv.initial_value, inv.investment_date) for inv in self.investments_labour],
                columns=['initial_value', 'investment_date']
            )
            next_period = period + pd.DateOffset(years=1)
            current_wsr_inflow = wsr_df[
                (wsr_df['investment_date'] >= period) &
                (wsr_df['investment_date'] < next_period)
                ]['initial_value'].sum()
            cumulative_wsr += current_wsr_inflow

            # Capital Zuflüsse
            cap_df = pd.DataFrame(
                [(inv.initial_value, inv.investment_date) for inv in self.investments_capital],
                columns=['initial_value', 'investment_date']
            )
            current_cap_inflow = cap_df[
                (cap_df['investment_date'] >= period) &
                (cap_df['investment_date'] < next_period)
                ]['initial_value'].sum()
            cumulative_capital += current_cap_inflow

            # Gross EV
            current_gross_ev = cumulative_wsr + cumulative_capital + cumulative_hocf

            # --- C. Entry Valuation (Aktivierung) ---
            active_all = [i for i in self.investments_capital + self.investments_labour if i.is_active]
            total_oblig_pre = sum(i.oblig for i in active_all)

            for group in [self.investments_capital, self.investments_labour]:
                for inv in group:
                    if not inv.is_active and inv.investment_date <= period:
                        # 1. Regulärer Net EV berechnen
                        regular_net_ev = current_gross_ev - (total_oblig_pre + inv.initial_value)

                        # 2. Individuellen Discount anwenden
                        # Wenn inv.entry_discount 0.5 ist, reduzieren wir den Einstiegswert um 50%
                        # Das erhöht den späteren Performance-Hebel massiv.
                        discounted_net_ev = regular_net_ev * (1.0 - inv.entry_discount)

                        inv.activate(discounted_net_ev)
                        total_oblig_pre += inv.initial_value

            # Update active lists
            active_capital = [i for i in self.investments_capital if i.is_active]
            active_labour = [i for i in self.investments_labour if i.is_active]

            # --- D. Payout & Distribution Logic ---

            # 1. Töpfe berechnen
            pot_capital = current_hocf_cash * self.payout_ratio_capital
            pot_labour = current_hocf_cash * self.payout_ratio_labour

            # 2. Verteilung (Hybrid Weight)
            total_actual_payout = 0.0

            def distribute_pot(investors, pot_amount):
                distributable_invs = [i for i in investors if i.oblig > 0]

                weights = {}
                total_weight = 0.0

                for inv in distributable_invs:
                    # Hybrid Logic: Verhindert Asymptote
                    # Wenn Schuld < Initial, bleibt Gewichtung auf Initial
                    if inv.oblig > inv.initial_value:
                        w = inv.oblig
                    else:
                        w = inv.initial_value
                    weights[inv.id] = w
                    total_weight += w

                budgets = {}
                if total_weight > 0:
                    for inv in distributable_invs:
                        share = weights[inv.id] / total_weight
                        budgets[inv.id] = pot_amount * share
                return budgets

            budgets_capital = distribute_pot(active_capital, pot_capital)
            budgets_labour = distribute_pot(active_labour, pot_labour)

            all_budgets = {**budgets_capital, **budgets_labour}

            # 3. Update Cycle
            current_active_all = [i for i in self.investments_capital + self.investments_labour if i.is_active]
            total_oblig_for_update = sum(i.oblig for i in current_active_all)

            for inv in current_active_all:
                budget = all_budgets.get(inv.id, 0.0)
                inv.update(period, current_gross_ev, total_oblig_for_update, self.rmax, budget)

                if inv.history:
                    total_actual_payout += inv.history[-1]['Payout']

            # --- E. Charity & Rest ---
            fixed_charity_share = current_hocf_cash * (1 - self.payout_ratio_capital - self.payout_ratio_labour)

            pot_allocated = pot_capital + pot_labour
            unused_pot = max(0, pot_allocated - total_actual_payout)

            total_charity_inflow = max(0, fixed_charity_share + unused_pot)

            self.charity_pool += total_charity_inflow

            self.charity_history.append({
                'Period': period,
                'Charity_Inflow': total_charity_inflow,
                'Charity_Pool_Cumulative': self.charity_pool
            })

    def export_results(self):
        all_data_capital = []
        all_data_labour = []
        for inv in self.investments_capital:
            all_data_capital.extend(inv.history)
        for inv in self.investments_labour:
            all_data_labour.extend(inv.history)
        return pd.DataFrame(all_data_capital), pd.DataFrame(all_data_labour)

    def export_charity(self):
        return pd.DataFrame(self.charity_history)