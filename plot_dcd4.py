# plot_dcd4.py
import sys
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

try:
    import mdtraj as md
except ImportError:
    print("Ошибка: не установлен mdtraj. Установите: pip install mdtraj")
    sys.exit(1)

def main(topology, dcd):
    print(f"Загрузка: {topology} и {dcd}")
    
    # Загружаем траекторию
    try:
        traj = md.load(dcd, top=topology)
    except Exception as e:
        print(f"Ошибка загрузки: {e}")
        return

    print(f"Атомов: {traj.n_atoms}, кадров: {traj.n_frames}")

    if traj.n_frames < 2:
        print("ОШИБКА: в траектории меньше 2 кадров.")
        return

    # --- 1. RMSD (по всем атомам) ---
    print("Расчёт RMSD...")
    rmsd = md.rmsd(traj, traj, frame=0)
    # В mdtraj координаты в нм, RMSD тоже в нм. Переводим в Å.
    rmsd_angstrom = rmsd * 10.0

    # --- 2. MSD (по всем атомам) ---
    print("Расчёт MSD...")
    # В mdtraj координаты в нм. Переводим в Å для расчёта MSD.
    coords_angstrom = traj.xyz * 10.0
    # Вычитаем центр масс, чтобы убрать общий дрейф
    coords_centered = coords_angstrom - coords_angstrom.mean(axis=1, keepdims=True)
    # Смещение относительно первого кадра
    displacement = coords_centered - coords_centered[0]
    msd = np.mean(np.sum(displacement**2, axis=2), axis=1)  # уже в Å^2

    # --- 3. RDF (между азотом аммиака и углеродом CO2) ---
    print("Расчёт RDF...")
    try:
        # Ищем атомы по именам остатков (подстройте под вашу топологию)
        nh3_n = traj.topology.select("resname AMM1 and name N1")
        co2_c = traj.topology.select("resname CO2 and name C")
        if len(nh3_n) > 0 and len(co2_c) > 0:
            # compute_rdf возвращает расстояния в нм, переводим в Å
            rdf, rdf_bins = md.compute_rdf(traj, [(nh3_n[0], co2_c[0])], r_range=(0, 1.5), bin_width=0.01, periodic=True)
            rdf_bins_angstrom = rdf_bins * 10.0
        else:
            rdf, rdf_bins_angstrom = None, None
            print("Не удалось найти атомы для RDF (проверьте имена остатков).")
    except Exception as e:
        print(f"RDF не рассчитан: {e}")
        rdf, rdf_bins_angstrom = None, None

    # --- Время ---
    if hasattr(traj, 'timestep') and traj.timestep is not None:
        # timestep в mdtraj обычно в пикосекундах
        time_ps = np.arange(traj.n_frames) * traj.timestep
        xlabel = "Время (пс)"
    else:
        time_ps = np.arange(traj.n_frames)
        xlabel = "Кадр"

    # --- Построение графиков ---
    fig, axes = plt.subplots(3, 1, figsize=(9, 12))

    # RMSD
    axes[0].plot(time_ps, rmsd_angstrom, 'b-', linewidth=1)
    axes[0].set_xlabel(xlabel)
    axes[0].set_ylabel("RMSD (Å)")
    axes[0].set_title("RMSD относительно первого кадра")
    axes[0].grid(True, alpha=0.3)

    # MSD
    axes[1].plot(time_ps, msd, 'r-', linewidth=1)
    axes[1].set_xlabel(xlabel)
    axes[1].set_ylabel("MSD (Å²)")
    axes[1].set_title("Среднеквадратичное смещение (MSD)")
    axes[1].grid(True, alpha=0.3)

    # RDF
    if rdf is not None:
        axes[2].plot(rdf_bins_angstrom, rdf, 'g-', linewidth=1)
        axes[2].set_xlabel("Расстояние (Å)")
        axes[2].set_ylabel("g(r)")
        axes[2].set_title("RDF: N(аммиак) — C(CO₂)")
        axes[2].grid(True, alpha=0.3)
    else:
        axes[2].text(0.5, 0.5, "RDF не рассчитан\n(проверьте имена остатков)", transform=axes[2].transAxes, ha='center')

    plt.tight_layout()
    out = "analysis_plot.png"
    plt.savefig(out, dpi=150, bbox_inches='tight')
    plt.close()
    print(f"График сохранён: {out}")

if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Использование: python3 plot_dcd4.py <топология> <dcd> [лог]")
        sys.exit(1)
    main(sys.argv[1], sys.argv[2])
