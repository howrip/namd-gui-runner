# distance_atoms.py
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
    
    try:
        traj = md.load(dcd, top=topology)
    except Exception as e:
        print(f"Ошибка загрузки: {e}")
        return

    print(f"Атомов: {traj.n_atoms}, кадров: {traj.n_frames}")

    if traj.n_frames < 2:
        print("ОШИБКА: в траектории меньше 2 кадров.")
        return

    # --- 1. Находим индексы нужных атомов ---
    # Азот аммиака: resname AMM1, name N1
    nh3_n = traj.topology.select("resname AMM1 and name N1")
    # Углерод CO2: resname CO2, name C
    co2_c = traj.topology.select("resname CO2 and name C")

    if len(nh3_n) == 0:
        print("ОШИБКА: не найден атом N1 в остатке AMM1 (аммиак).")
        print("Доступные остатки и атомы (первые 10):")
        for res in traj.topology.residues[:10]:
            print(f"  {res.name}: {[a.name for a in res.atoms]}")
        return

    if len(co2_c) == 0:
        print("ОШИБКА: не найден атом C в остатке CO2.")
        return

    # Берем первый (и единственный) атом каждого типа
    idx_n = nh3_n[0]
    idx_c = co2_c[0]
    print(f"Атом азота аммиака: индекс {idx_n}")
    print(f"Атом углерода CO2: индекс {idx_c}")

    # --- 2. Считаем расстояние для каждого кадра ---
    # traj.xyz имеет форму (n_frames, n_atoms, 3)
    # Вычитаем координаты и считаем евклидово расстояние
    pos_n = traj.xyz[:, idx_n, :]  # (n_frames, 3)
    pos_c = traj.xyz[:, idx_c, :]  # (n_frames, 3)
    diff = pos_n - pos_c
    distances = np.sqrt(np.sum(diff**2, axis=1))  # (n_frames,)

    # --- 3. Строим график ---
    # Время: если есть timestep, используем его, иначе просто номер кадра
    if hasattr(traj, 'timestep') and traj.timestep is not None:
        time_ps = np.arange(traj.n_frames) * traj.timestep
        xlabel = "Время (пс)"
    else:
        time_ps = np.arange(traj.n_frames)
        xlabel = "Кадр"

    plt.figure(figsize=(10, 5))
    plt.plot(time_ps, distances, 'b-', linewidth=1)
    plt.xlabel(xlabel)
    plt.ylabel("Расстояние N(аммиак) — C(CO₂), Å")
    plt.title("Расстояние между аммиаком и CO₂")
    plt.grid(True, alpha=0.3)
    
    # Добавим горизонтальную линию — среднее расстояние
    mean_dist = np.mean(distances)
    plt.axhline(y=mean_dist, color='r', linestyle='--', linewidth=0.8, 
                label=f'Среднее: {mean_dist:.2f} Å')
    plt.legend()
    
    out = "distance_plot.png"
    plt.savefig(out, dpi=150, bbox_inches='tight')
    plt.close()
    print(f"График сохранён: {out}")
    print(f"Минимальное расстояние: {np.min(distances):.2f} Å")
    print(f"Максимальное расстояние: {np.max(distances):.2f} Å")
    print(f"Среднее расстояние: {mean_dist:.2f} Å")

if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Использование: python3 distance_atoms.py <топология> <dcd>")
        sys.exit(1)
    main(sys.argv[1], sys.argv[2])