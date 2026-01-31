import pandas as pd
import numpy as np

from scenario import Scenario
from investment import Investment
from simulationEngine import SimulationEngine

# --- GLOBALE KONFIGURATION ---
R_MAX_BASE = 0.06

# Einheitliches Beta für Fairness (Cap ca. 3,0x)
BETA_CAPITAL = 0.2
BETA_LABOUR = 0.2

# Payout Ratios (Dienen als "Topf" für die Auszahlung an fällige Investoren)
PAYOUT_RATIO_CAPITAL = 0.2
PAYOUT_RATIO_LABOUR = 0.2

if __name__ == "__main__":
    # Daten laden
    try:
        scenario = Scenario(file='input_scenario.xlsx')
        df_inv_capital = pd.read_excel('input_capital.xlsx')
        df_inv_labour = pd.read_excel('input_labour.xlsx')
    except Exception as e:
        print(f"Fehler beim Laden der Excel-Dateien: {e}")
        # Hier könnte man Dummy-Daten erzeugen, falls keine Dateien da sind
        exit()

    print("Starte Simulationen...")

    # Capital Investoren initialisieren
    investments_capital = []
    for _, row in df_inv_capital.iterrows():
        # Optionale Spalten sicher laden (Default: 10 Jahre Laufzeit)
        duration = row.get('duration', 10)
        call_date = row.get('call_date', None)
        if pd.isna(call_date): call_date = None

        investments_capital.append(
            Investment(row['id'],
                       row['value'],
                       row['r_b'],
                       row['investment_date'],
                       beta=BETA_CAPITAL,
                       duration=duration,
                       call_date=call_date)
        )

    # Labour Investoren initialisieren
    investments_labour = []
    for _, row in df_inv_labour.iterrows():
        duration = row.get('duration', 10)
        call_date = row.get('call_date', None)
        if pd.isna(call_date): call_date = None

        investments_labour.append(
            Investment(row['id'],
                       row['value'],
                       row['r_b'],
                       row['investment_date'],
                       beta=BETA_LABOUR,
                       duration=duration,
                       call_date=call_date)
        )

    # Engine starten
    # WICHTIG: initial_sweat_equity definieren (z.B. 300k),
    # damit der Firmenwert im ersten Jahr nicht negativ ist.
    engine = SimulationEngine(scenario=scenario,
                              investments_capital=investments_capital,
                              investments_labour=investments_labour,
                              payout_ratio_capital=PAYOUT_RATIO_CAPITAL,
                              payout_ratio_labour=PAYOUT_RATIO_LABOUR,
                              rmax=R_MAX_BASE,
                              initial_sweat_equity=1_500_000)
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