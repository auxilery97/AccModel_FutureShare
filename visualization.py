import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import matplotlib.ticker as ticker
import numpy as np


# --- HILFSFUNKTION: DATEN LADEN & VORBEREITEN ---
def _prepare_data(res_capital_path, res_labour_path, scenario_path, labour_input_path, capital_input_path,
                  base_valuation):
    try:
        df_cap = pd.read_csv(res_capital_path)
        df_lab = pd.read_csv(res_labour_path)
        df_scenario = pd.read_excel(scenario_path)
        df_labour_input = pd.read_excel(labour_input_path)
        df_capital_input = pd.read_excel(capital_input_path)
    except Exception as e:
        print(f"[Data Error] Konnte Dateien nicht laden: {e}")
        return None

    for df in [df_cap, df_lab, df_scenario, df_labour_input, df_capital_input]:
        date_cols = [c for c in df.columns if 'period' in c.lower() or 'date' in c.lower()]
        for col in date_cols:
            df[col] = pd.to_datetime(df[col])

    for df in [df_scenario, df_labour_input, df_capital_input]:
        df.columns = [c.lower() for c in df.columns]

    df_all_res = pd.concat([df_cap, df_lab], ignore_index=True)
    df_agg = df_all_res.groupby('Period').agg({
        'Gross_EV': 'max',
        'Oblig_End': 'sum'
    }).reset_index().sort_values('Period')

    df_agg['Net_EV'] = df_agg['Gross_EV'] - df_agg['Oblig_End']

    if 'hocf_value' not in df_scenario.columns:
        ocf = df_scenario.get('ocf', 0)
        prov = df_scenario.get('provisions', 0)
        min_ocf = df_scenario.get('ocf_min', 0)
        df_scenario['hocf_value'] = ocf - prov - min_ocf

    df_scenario = df_scenario.sort_values('period')
    df_scenario['Cum_HOCF'] = df_scenario['hocf_value'].cumsum()

    periods = df_agg['Period'].unique()
    wsr_stack = []
    cap_stack = []

    for p in periods:
        stichtag = pd.Timestamp(p) + pd.DateOffset(days=1)
        curr_wsr = df_labour_input[df_labour_input['investment_date'] < stichtag]['value'].sum()
        curr_cap = df_capital_input[df_capital_input['investment_date'] < stichtag]['value'].sum()
        wsr_stack.append(curr_wsr)
        cap_stack.append(curr_cap)

    df_agg['Base_Val'] = base_valuation
    df_agg['Cum_WSR'] = wsr_stack
    df_agg['Cum_Cap'] = cap_stack

    df_agg = pd.merge_asof(df_agg, df_scenario[['period', 'Cum_HOCF']], left_on='Period', right_on='period',
                           direction='backward')

    df_agg['Stack_1'] = df_agg['Base_Val']
    df_agg['Stack_2'] = df_agg['Stack_1'] + df_agg['Cum_Cap']
    df_agg['Stack_3'] = df_agg['Stack_2'] + df_agg['Cum_WSR']

    return df_agg


def plot_gross_ev_composition(res_capital_path, res_labour_path, scenario_path, labour_input_path, capital_input_path,
                              base_valuation):
    df = _prepare_data(res_capital_path, res_labour_path, scenario_path, labour_input_path, capital_input_path,
                       base_valuation)
    if df is None: return

    sns.set_style("whitegrid")
    fig, ax = plt.subplots(figsize=(14, 7))

    x = df['Period']

    ax.fill_between(x, 0, df['Stack_1'], color='#e0e0e0', alpha=0.6, label='1. Base Valuation (Idee)')
    ax.fill_between(x, df['Stack_1'], df['Stack_2'], color='#90caf9', alpha=0.7, label='2. Kapital-Investments (Cash)')
    ax.fill_between(x, df['Stack_2'], df['Stack_3'], color='#ffcc80', alpha=0.7, label='3. Arbeits-Investments (WSR)')

    ax.fill_between(x, df['Stack_3'], df['Gross_EV'],
                    where=(df['Gross_EV'] >= df['Stack_3']),
                    interpolate=True, color='#a5d6a7', alpha=0.8, label='4. Kumulierter Gewinn (HOCF +)')

    ax.fill_between(x, df['Stack_3'], df['Gross_EV'],
                    where=(df['Gross_EV'] < df['Stack_3']),
                    interpolate=True, color='#ef9a9a', alpha=0.9, label='4. Kumulierter Verlust (HOCF -)')

    ax.plot(x, df['Gross_EV'], color='black', linewidth=2.5, label='=> Resultierender Gross EV')

    ax.set_title('Herkunft des Unternehmenswertes (Assets)', fontsize=16, fontweight='bold')
    ax.set_ylabel('Unternehmenswert (EUR)', fontsize=12)
    ax.yaxis.set_major_formatter(ticker.FuncFormatter(lambda x, pos: f'{x / 1_000_000:.1f}M'))
    ax.legend(loc='upper left', fontsize=10)

    plt.tight_layout()
    plt.savefig('plot_1_gross_ev_composition.png', dpi=300)
    print("Plot 1 gespeichert: plot_1_gross_ev_composition.png")


def plot_net_value_composition(res_capital_path, res_labour_path, scenario_path, labour_input_path, capital_input_path,
                               base_valuation):
    # Datenvorbereitung
    df = _prepare_data(res_capital_path, res_labour_path, scenario_path, labour_input_path, capital_input_path,
                       base_valuation)
    if df is None: return

    sns.set_style("whitegrid")
    fig, ax = plt.subplots(figsize=(14, 7))
    x = df['Period']

    # 1. Gross EV (Die Obergrenze des Assets)
    ax.plot(x, df['Gross_EV'], color='black', linewidth=1.5, linestyle=':', alpha=0.6, label='Gross EV (Asset-Wert)')

    # 2. Obligations (Die Schuldenlast)
    ax.plot(x, df['Oblig_End'], color='#d32f2f', linewidth=2, label='Gesamt-Verbindlichkeiten')

    # 3. NET EV (Die entscheidende Linie: Was ist die Firma "Netto" wert?)
    # Diese Linie zeigt direkt den "Einstiegskurs" bzw. den verfügbaren Wert.
    ax.plot(x, df['Net_EV'], color='#2e7d32', linewidth=3, label='Net EV (Eigenkapital-Wert)')

    # --- FLÄCHEN (zur Orientierung) ---

    # Rote Fläche: Schulden (bis zur Höhe der Oblig oder Gross EV, je nachdem was kleiner ist)
    min_val = np.minimum(df['Oblig_End'], df['Gross_EV'])
    min_val_floored = np.maximum(min_val, 0)
    ax.fill_between(x, 0, min_val_floored, color='#ffcdd2', alpha=0.4)  # Leichte rote Untermalung

    # Schraffur: Wenn wir "Unter Wasser" sind (Schulden > Gross EV)
    # Zeigt an, wie viel Wert fehlt.
    ax.fill_between(x, df['Gross_EV'], df['Oblig_End'], where=(df['Oblig_End'] > df['Gross_EV']),
                    interpolate=True, color='red', alpha=0.1, hatch='//', label='Unterdeckung (Insolvenzrisiko)')

    # Grüne Fläche (Optional): Nur ganz leicht unter der Net-EV Linie, damit es plastisch wirkt
    # Wir füllen von 0 bis Net_EV (aber nur wo positiv)
    ax.fill_between(x, 0, df['Net_EV'], where=(df['Net_EV'] > 0),
                    interpolate=True, color='#4caf50', alpha=0.1)

    # Nulllinie hervorheben
    ax.axhline(0, color='black', linewidth=1)

    # Formatierung
    ax.set_title('Entwicklung: Netto-Unternehmenswert vs. Verbindlichkeiten', fontsize=16, fontweight='bold')
    ax.set_ylabel('EUR', fontsize=12)
    ax.yaxis.set_major_formatter(ticker.FuncFormatter(lambda x, pos: f'{x / 1_000_000:.1f}M'))

    # Legende oben links
    ax.legend(loc='upper left', fontsize=10)

    plt.tight_layout()
    plt.savefig('plot_2_net_value_composition.png', dpi=300)
    print("Plot 2 gespeichert: plot_2_net_value_composition.png")


def plot_capital_investor_obligations(res_capital_path):
    try:
        df = pd.read_csv(res_capital_path)
    except Exception as e:
        print(f"[Plot 3 Error] Konnte {res_capital_path} nicht laden: {e}")
        return

    if 'Period' in df.columns:
        df['Period'] = pd.to_datetime(df['Period'])

    sns.set_style("whitegrid")
    fig, ax = plt.subplots(figsize=(14, 7))

    sns.lineplot(data=df, x='Period', y='Oblig_End', hue='Investor', marker='o', linewidth=2, ax=ax, palette='viridis')

    ax.set_title('Verlauf der Restschuld pro Kapital-Investor', fontsize=16, fontweight='bold')
    ax.set_ylabel('Offene Verbindlichkeit (EUR)', fontsize=12)
    ax.yaxis.set_major_formatter(ticker.FuncFormatter(lambda x, pos: f'{x / 1_000_000:.1f}M'))

    ax.legend(title='Investor', loc='upper left', fontsize=10)

    plt.tight_layout()
    plt.savefig('plot_3_capital_obligations.png', dpi=300)
    print("Plot 3 gespeichert: plot_3_capital_obligations.png")


def plot_capital_investor_payouts(res_capital_path):
    try:
        df = pd.read_csv(res_capital_path)
    except Exception as e:
        print(f"[Plot 4 Error] Konnte {res_capital_path} nicht laden: {e}")
        return

    if 'Period' in df.columns:
        df['Period'] = pd.to_datetime(df['Period'])

    sns.set_style("whitegrid")
    fig, ax = plt.subplots(figsize=(14, 7))

    sns.lineplot(data=df, x='Period', y='Cumulative_Payout', hue='Investor', marker='s', linewidth=2, ax=ax,
                 palette='viridis')

    ax.set_title('Kumulierte Auszahlungen pro Kapital-Investor', fontsize=16, fontweight='bold')
    ax.set_ylabel('Kumulierte Auszahlung (EUR)', fontsize=12)
    ax.yaxis.set_major_formatter(ticker.FuncFormatter(lambda x, pos: f'{x / 1_000_000:.1f}M'))

    ax.legend(title='Investor', loc='upper left', fontsize=10)

    plt.tight_layout()
    plt.savefig('plot_4_capital_payouts.png', dpi=300)
    print("Plot 4 gespeichert: plot_4_capital_payouts.png")


def plot_investor_performance(res_capital_path, res_labour_path):
    """
    Plots the performance factor for all investors (Capital and Labour) over time.
    """
    try:
        df_cap = pd.read_csv(res_capital_path)
        df_lab = pd.read_csv(res_labour_path)
    except Exception as e:
        print(f"[Plot 5 Error] Konnte Ergebnisse nicht laden: {e}")
        return

    df_cap['Type'] = 'Capital'
    df_lab['Type'] = 'Labour'

    df_all = pd.concat([df_cap, df_lab], ignore_index=True)

    if 'Period' in df_all.columns:
        df_all['Period'] = pd.to_datetime(df_all['Period'])

    sns.set_style("whitegrid")
    fig, ax = plt.subplots(figsize=(14, 7))

    sns.lineplot(
        data=df_all,
        x='Period',
        y='Perf_Factor',
        hue='Investor',
        style='Type',
        markers=True,
        dashes=False,
        linewidth=2,
        ax=ax,
        palette='viridis'
    )

    ax.axhline(0, color='black', linestyle='--', linewidth=1, alpha=0.5)

    ax.set_title('Entwicklung der Performance-Faktoren (Virtual Equity)', fontsize=16, fontweight='bold')
    ax.set_ylabel('Performance Faktor (Multiplikator)', fontsize=12)

    ax.legend(loc='upper left', fontsize=10)

    plt.tight_layout()
    plt.savefig('plot_5_investor_performance.png', dpi=300)
    print("Plot 5 gespeichert: plot_5_investor_performance.png")
    plt.show()