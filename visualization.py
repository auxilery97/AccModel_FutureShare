import matplotlib.pyplot as plt
import seaborn as sns

# --- PLOTTING FUNKTION 1: EINZEL-SZENARIO (Mit EV Graph) ---
def plot_single_scenario(results, charity, title_prefix):
    sns.set_style("whitegrid")
    # NEU: 4 Zeilen statt 3
    fig, axes = plt.subplots(4, 1, figsize=(10, 20))

    # 1. Exit-Pfad
    if not results.empty:
        inv1 = results['Investor'].unique()[0]
        d1 = results[results['Investor'] == inv1]
        axes[0].plot(d1['Period'], d1['Oblig_End'], label='Restschuld (Oblig)', color='blue', linewidth=2)
        axes[0].plot(d1['Period'], d1['Cumulative_Payout'], label='Bereits Ausbezahlt (Cash)', color='green',
                     linestyle='--')
        axes[0].set_title(f'{title_prefix}: Exit-Pfad für Investor {inv1}')
        axes[0].set_ylabel('Euro')
        axes[0].legend()

    # 2. Abbau Verbindlichkeiten
    sns.lineplot(data=results, x='Period', y='Oblig_End', hue='Investor', ax=axes[1], marker='o')
    axes[1].set_title(f'{title_prefix}: Abbau der Verbindlichkeiten')
    axes[1].set_ylabel('Verbleibende Oblig')

    # 3. Charity Pool
    axes[2].fill_between(charity['Period'], charity['Charity_Pool'], color='purple', alpha=0.3)
    axes[2].plot(charity['Period'], charity['Charity_Pool'], color='purple')
    axes[2].set_title(f'{title_prefix}: Wachstum des Charity Pools')
    axes[2].set_ylabel('Euro')

    # 4. NEU: EV Entwicklung (Gross vs Net)
    # Wir nehmen Daten eines Investors, da EV global ist
    if not results.empty:
        inv_data = results[results['Investor'] == results['Investor'].unique()[0]]
        axes[3].plot(inv_data['Period'], inv_data['Gross_EV'], color='gray', linestyle='--', label='Gross EV (Assets)')
        axes[3].plot(inv_data['Period'], inv_data['Net_EV'], color='green', linewidth=2, label='Net EV (Equity Value)')
        axes[3].set_title(f'{title_prefix}: Unternehmenswert (Gross vs. Net)')
        axes[3].set_ylabel('Euro')
        axes[3].legend()

    plt.tight_layout()
    filename = f'plot_single_{title_prefix.replace(":", "").replace(" ", "_")}.png'
    plt.savefig(filename)
    print(f"--> Einzel-Plot gespeichert: {filename}")
    plt.show()


# --- PLOTTING FUNKTION 2: VERGLEICH (Mit EV Zeile) ---
def plot_comparison(all_results, all_charity):
    sns.set_style("whitegrid")
    # NEU: 4 Zeilen, 2 Spalten
    fig, axes = plt.subplots(4, 2, figsize=(16, 20))

    scenarios = all_results['Scenario'].unique()
    sc1 = scenarios[0]  # Normal
    sc2 = scenarios[1]  # Krise

    # --- Zeile 1: Oblig ---
    sns.lineplot(data=all_results[all_results['Scenario'] == sc1], x='Period', y='Oblig_End', hue='Investor',
                 ax=axes[0, 0])
    axes[0, 0].set_title(f'{sc1}: Abbau der Ansprüche')
    axes[0, 0].set_ylabel('Oblig (€)')
    axes[0, 0].legend().remove()

    sns.lineplot(data=all_results[all_results['Scenario'] == sc2], x='Period', y='Oblig_End', hue='Investor',
                 ax=axes[0, 1])
    axes[0, 1].set_title(f'{sc2}: Abbau der Ansprüche')

    # --- Zeile 2: Perf Factor ---
    sns.lineplot(data=all_results[all_results['Scenario'] == sc1], x='Period', y='Perf_Factor', hue='Investor',
                 ax=axes[1, 0])
    axes[1, 0].set_title(f'{sc1}: Performance Faktor')
    axes[1, 0].axhline(0, color='gray', linestyle='--')
    axes[1, 0].legend().remove()

    sns.lineplot(data=all_results[all_results['Scenario'] == sc2], x='Period', y='Perf_Factor', hue='Investor',
                 ax=axes[1, 1])
    axes[1, 1].set_title(f'{sc2}: Performance Faktor')
    axes[1, 1].axhline(0, color='red', linestyle='-', linewidth=1.5)

    # --- Zeile 3: Charity ---
    c1 = all_charity[all_charity['Scenario'] == sc1]
    axes[2, 0].plot(c1['Period'], c1['Charity_Pool'], color='purple')
    axes[2, 0].fill_between(c1['Period'], c1['Charity_Pool'], color='purple', alpha=0.3)
    axes[2, 0].set_title(f'{sc1}: Charity Pool')

    c2 = all_charity[all_charity['Scenario'] == sc2]
    axes[2, 1].plot(c2['Period'], c2['Charity_Pool'], color='darkred')
    axes[2, 1].fill_between(c2['Period'], c2['Charity_Pool'], color='darkred', alpha=0.3)
    axes[2, 1].set_title(f'{sc2}: Charity Pool')

    # --- Zeile 4: EV Entwicklung (NEU) ---
    # SC1 EV
    d1 = all_results[
        (all_results['Scenario'] == sc1) & (all_results['Investor'] == all_results['Investor'].unique()[0])]
    axes[3, 0].plot(d1['Period'], d1['Gross_EV'], color='gray', linestyle='--', label='Gross EV')
    axes[3, 0].plot(d1['Period'], d1['Net_EV'], color='green', label='Net EV')
    axes[3, 0].set_title(f'{sc1}: Unternehmenswert')
    axes[3, 0].legend()

    # SC2 EV
    d2 = all_results[
        (all_results['Scenario'] == sc2) & (all_results['Investor'] == all_results['Investor'].unique()[0])]
    axes[3, 1].plot(d2['Period'], d2['Gross_EV'], color='gray', linestyle='--', label='Gross EV')
    axes[3, 1].plot(d2['Period'], d2['Net_EV'], color='green', label='Net EV')
    axes[3, 1].set_title(f'{sc2}: Unternehmenswert')
    axes[3, 1].legend()

    plt.tight_layout()
    plt.savefig('plot_comparison.png')
    print("--> Vergleichs-Plot gespeichert: plot_comparison.png")
    plt.show()