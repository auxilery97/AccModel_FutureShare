import pandas as pd
import numpy as np

from scenario import Scenario
from investment import Investment
from simulationEngine import SimulationEngine
from visualization import (plot_gross_ev_composition,
                           plot_net_value_composition,
                           plot_capital_investor_obligations,
                           plot_capital_investor_payouts,
                           plot_investor_performance, )

# --- GLOBALE KONFIGURATION ---
R_MAX_BASE = 0.06

# Einheitliches Beta für Fairness (Cap ca. 3,0x bei 0.3, 5x bei 0.2)
BETA_CAPITAL = 0.2
BETA_LABOUR = 0.2

# Payout Ratios
PAYOUT_RATIO_CAPITAL = 0.2
PAYOUT_RATIO_LABOUR = 0.1 # Labour thesauriert Gewinne (Turbo an)

BASE_VALUATION = 1_500_000

if __name__ == "__main__":
    # Daten laden
    try:
        scenario = Scenario(file='input_scenario.xlsx')
        df_inv_capital = pd.read_excel('input_capital.xlsx')
        df_inv_labour = pd.read_excel('input_labour.xlsx')
    except Exception as e:
        print(f"Fehler beim Laden der Excel-Dateien: {e}")
        exit()

    print("Starte Simulationen (mit individuellem Discount aus Excel)...")


    # Helper Funktion zum Erstellen der Investoren
    def create_investments_from_df(df, beta_default):
        inv_list = []
        for _, row in df.iterrows():
            # Duration & Call Date sicher lesen
            duration = row.get('duration', 10)
            call_date = row.get('call_date', None)
            if pd.isna(call_date): call_date = None

            # --- DISCOUNT LESEN ---
            # Liest die Spalte 'discount'. Falls leer/nicht existent -> 0.0
            discount = row.get('discount', 0.0)
            if pd.isna(discount): discount = 0.0

            inv_list.append(
                Investment(
                    id=row['id'],
                    value=row['value'],
                    r_b=row['r_b'],
                    investment_date=row['investment_date'],
                    beta=beta_default,
                    duration=duration,
                    call_date=call_date,
                    entry_discount=discount  # <--- HIER ÜBERGEBEN
                )
            )
        return inv_list


    # Initialisieren
    investments_capital = create_investments_from_df(df_inv_capital, BETA_CAPITAL)
    investments_labour = create_investments_from_df(df_inv_labour, BETA_LABOUR)

    # Engine starten
    engine = SimulationEngine(scenario=scenario,
                              investments_capital=investments_capital,
                              investments_labour=investments_labour,
                              payout_ratio_capital=PAYOUT_RATIO_CAPITAL,
                              payout_ratio_labour=PAYOUT_RATIO_LABOUR,
                              rmax=R_MAX_BASE,
                              initial_sweat_equity=BASE_VALUATION)
    engine.run()

    # Ergebnisse exportieren
    res_list = engine.export_results()
    df_res_cap = res_list[0]
    df_res_lab = res_list[1]
    charity = engine.export_charity()

    print("Simulation beendet.")

    # Speichern
    df_res_cap.to_csv('results_capital.csv', index=False)
    df_res_lab.to_csv('results_labour.csv', index=False)
    charity.to_csv('results_charity.csv', index=False)
    print("Ergebnisse erfolgreich gespeichert.")

    # Plots (alles wie gehabt)
    try:
        print("Erstelle Plot 1: Gross EV Zusammensetzung...")
        plot_gross_ev_composition(
            res_capital_path='results_capital.csv',
            res_labour_path='results_labour.csv',
            scenario_path='input_scenario.xlsx',
            labour_input_path='input_labour.xlsx',
            capital_input_path='input_capital.xlsx',
            base_valuation=BASE_VALUATION
        )

        print("Erstelle Plot 2: Net EV Verteilung...")
        plot_net_value_composition(
            res_capital_path='results_capital.csv',
            res_labour_path='results_labour.csv',
            scenario_path='input_scenario.xlsx',
            labour_input_path='input_labour.xlsx',
            capital_input_path='input_capital.xlsx',
            base_valuation=BASE_VALUATION
        )

        print("Erstelle Plot 3: Verbindlichkeiten ggü.Investoren Vergleich...")
        plot_capital_investor_obligations(
            res_capital_path='results_capital.csv'
        )

        print("Erstelle Plot 4: Auszahlungen Investoren Vergleich...")
        plot_capital_investor_payouts(
            res_capital_path='results_capital.csv'
        )

        print("Erstelle Plot 5: Performance Vergleich...")
        plot_investor_performance(
            res_capital_path='results_capital.csv',
            res_labour_path='results_labour.csv'
        )
    except Exception as e:
        print(f"Fehler beim Plotten: {e}")