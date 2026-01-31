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
        cumulative_hocf = 0.0

        for period in periods:
            # --- A. Daten für die aktuelle Periode holen ---
            scenario_data = self.scenario.get_data_by_period(period)
            if scenario_data is None: continue

            current_hocf_value = scenario_data['hocf_value']
            current_hocf_cash = scenario_data['hocf_cash']

            # --- B. Kumulationen aktualisieren ---
            cumulative_hocf += current_hocf_value

            # WSR Zuflüsse (nur neue addieren)
            wsr_df = pd.DataFrame([(inv.initial_value, inv.investment_date) for inv in self.investments_labour],
                                  columns=['initial_value', 'investment_date'])
            next_period = period + pd.DateOffset(years=1)
            current_wsr_inflow = wsr_df[
                (wsr_df['investment_date'] >= period) &
                (wsr_df['investment_date'] < next_period)
                ]['initial_value'].sum()

            cumulative_wsr += current_wsr_inflow

            # --- C. GLOBALEN Gross EV berechnen ---
            current_gross_ev = cumulative_wsr + cumulative_hocf

            # --- D. Investoren verarbeiten ---

            investor_groups = [
                (self.investments_capital, self.payout_ratio_capital),
                (self.investments_labour, self.payout_ratio_labour)
            ]

            # Tracking für diese Periode
            total_actual_payout = 0.0
            pot_assigned_period = 0.0

            # 1. Aktivierung (Basis: Net-EV VOR Zinsen/Tilgung)
            all_active_investors = [i for i in self.investments_capital + self.investments_labour if i.is_active]
            total_oblig_all_start = sum(i.oblig for i in all_active_investors)

            for investments, _ in investor_groups:
                for inv in investments:
                    if not inv.is_active and inv.investment_date <= period:
                        net_ev_at_entry = current_gross_ev - total_oblig_all_start
                        inv.activate(net_ev_at_entry)

            # 2. Update Logik (Verzinsung & Payout)
            all_active_investors = [i for i in self.investments_capital + self.investments_labour if i.is_active]
            total_oblig_all_prev = sum(i.oblig for i in all_active_investors)

            for investments, ratio in investor_groups:
                active_group_invs = [i for i in investments if i.is_active]

                # Der Payout-Topf für diese Gruppe
                payout_pot = current_hocf_cash * ratio
                pot_assigned_period += payout_pot

                # Filter: Wer bekommt Geld?
                # 1. Calls (Vorzeitiger Exit)
                called_invs = [i for i in active_group_invs if (i.call_date is not None) and (i.call_date == period)]
                # 2. Mature (Fällige Investoren)
                mature_invs = [i for i in active_group_invs if (i.maturity_date <= period) and (i not in called_invs)]
                # 3. Running (Laufende Investoren - kriegen nix)
                running_invs = [i for i in active_group_invs if i not in called_invs and i not in mature_invs]

                # --- Step 1: Handle CALLS (Sofortiger Exit hat Vorrang) ---
                for inv in called_invs:
                    # Budget = Unendlich (bzw. durch Cap limitiert im Update)
                    inv.update(period, current_gross_ev, total_oblig_all_prev, self.rmax, float('inf'))
                    total_actual_payout += inv.history[-1]['Payout']

                # --- Step 2: Handle MATURE (Verteilung nach Hybrid-Logik) ---
                remaining_pot = payout_pot

                # KEIN CLEANUP MEHR - Direktverteilung an alle Fälligen
                budgets = {inv.id: 0.0 for inv in mature_invs}

                if mature_invs and remaining_pot > 0:
                    weights = {}
                    total_weight = 0.0

                    for inv in mature_invs:
                        # HYBRID LOGIK:
                        # Wenn Obligations > Initial Investment: Gewicht = Obligations (Zinsberg abtragen)
                        # Wenn Obligations <= Initial Investment: Gewicht = Initial Investment (Exit beschleunigen)
                        if inv.oblig > inv.initial_value:
                            w = inv.oblig
                        else:
                            w = inv.initial_value

                        weights[inv.id] = w
                        total_weight += w

                    # Verteilung
                    if total_weight > 0:
                        for inv in mature_invs:
                            share = weights[inv.id] / total_weight
                            budgets[inv.id] = remaining_pot * share

                # Updates durchführen
                for inv in mature_invs:
                    my_budget = budgets.get(inv.id, 0.0)
                    inv.update(period, current_gross_ev, total_oblig_all_prev, self.rmax, my_budget)
                    total_actual_payout += inv.history[-1]['Payout']

                # --- Step 3: Handle RUNNING (Thesaurierung) ---
                for inv in running_invs:
                    inv.update(period, current_gross_ev, total_oblig_all_prev, self.rmax, 0.0)

            # --- E. Charity & Rest ---
            fixed_charity_share = current_hocf_cash * (1 - self.payout_ratio_capital - self.payout_ratio_labour)

            # Ungenutzte Töpfe fließen in Charity/Rücklagen
            unused_pot = pot_assigned_period - total_actual_payout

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

        return [pd.DataFrame(all_data_capital), pd.DataFrame(all_data_labour)]

    def export_charity(self):
        return pd.DataFrame(self.charity_history)