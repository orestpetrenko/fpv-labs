#!/usr/bin/env python3
"""Аналіз телеметрії лабораторної роботи №7 (QGroundControl CSV + .tlog).

Запуск:
    python3 analyze_telemetry.py --csv ../telemetry/<файл>.csv --tlog ../telemetry/<файл>.tlog --out ../graphs

Що робить:
  1. читає CSV (1 запис на секунду за годинником ПК);
  2. з .tlog бере час автопілота (time_boot_ms) і перераховує за ним час CSV
     (симуляція може йти повільніше за реальний час);
  3. знаходить етапи польоту і рахує показники для таблиці 7.4;
  4. зберігає 3 графіки: висота, повітряна і наземна швидкість від часу.
"""
import argparse
import datetime
import math
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from pymavlink import mavutil

TARGET = (-35.3631066, 149.1638863)   # цільова точка варіанта 42
MODES = {0: "STABILIZE", 3: "AUTO", 4: "GUIDED", 9: "LAND", 6: "RTL", 5: "LOITER"}


def read_tlog(path):
    """Повертає (wall, boot, heartbeats): час ПК, час автопілота, події режимів/arm."""
    m = mavutil.mavlink_connection(path, dtype=None)
    wall, boot, hb, prev = [], [], [], None
    while True:
        msg = m.recv_match(blocking=False)
        if msg is None:
            break
        t = msg.get_type()
        if t == "GLOBAL_POSITION_INT":
            wall.append(msg._timestamp)
            boot.append(msg.time_boot_ms / 1000.0)
        elif t == "HEARTBEAT" and msg.get_srcSystem() == 1 and msg.type != 6:
            key = (bool(msg.base_mode & 128), msg.custom_mode)
            if key != prev:
                hb.append((msg._timestamp, key[0], MODES.get(key[1], str(key[1]))))
                prev = key
    return np.array(wall), np.array(boot), hb


def csv_epoch(stamps, w0, w1, tz_hours):
    """Мітки CSV (локальний час) -> epoch. Якщо пояс не заданий, підбираємо за .tlog."""
    base = np.array([pd.Timestamp(s).tz_localize("UTC").timestamp() for s in stamps])
    if tz_hours is None:
        for h in range(-12, 15):
            if w0 - 600 <= base[0] - h * 3600 <= w1 + 600:
                tz_hours = h
                break
    return base - tz_hours * 3600, tz_hours


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", required=True)
    ap.add_argument("--tlog", required=True)
    ap.add_argument("--out", default="graphs")
    ap.add_argument("--tz-hours", type=float, default=None, help="пояс комп'ютера, де писався CSV (за замовчуванням підбирається)")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)

    d = pd.read_csv(a.csv, low_memory=False).copy()
    wall, boot, hb = read_tlog(a.tlog)
    ep, tz = csv_epoch(d["Timestamp"], wall[0], wall[-1], a.tz_hours)
    d["b"] = np.interp(ep, wall, boot)          # час автопілота, с

    alt = d["altitudeRelative"]
    up = d.b[alt > 0.1].iloc[0]                           # відрив
    top = d.b[alt >= 29.95].iloc[0]                       # набрано висоту
    desc = d.b[(d.b > top) & (d.climbRate < -0.3)].iloc[0]  # початок зниження
    end = d.b[(d.b > top) & (alt <= 0.05)].iloc[0]        # торкання землі
    d["s"] = d.b - up
    t_top, t_desc, t_end = top - up, desc - up, end - up

    moving = d.s[d.groundSpeed > 0.5]
    cruise = d[(d.s > moving.iloc[0] + 5) & (d.s < moving.iloc[-1] - 3)]   # без розгону і гальмування
    la, lo = d["gps.lat"].iloc[-1], d["gps.lon"].iloc[-1]
    err = math.hypot((lo - TARGET[1]) * 111195 * math.cos(math.radians(TARGET[0])), (la - TARGET[0]) * 111195)

    arm_t = next((t for t, armed, _ in hb if armed), None)
    dis_t = next((t for t, armed, _ in hb if not armed and arm_t and t > arm_t), None)
    arm_boot = np.interp(arm_t, wall, boot) if arm_t else d.b.iloc[0]
    dis_boot = np.interp(dis_t, wall, boot) if dis_t else None
    modes = []
    for t, armed, name in hb:
        if not modes or modes[-1] != name:
            modes.append(name)

    print("Пояс CSV відносно UTC:", tz, "год")
    print(f"Час зльоту (0 -> 30 м):        {t_top:.1f} с")
    print(f"Найбільша висота:              {alt.max():.1f} м")
    print(f"Найбільша швидкість:           повітряна {d.airSpeed.max():.1f}, наземна {d.groundSpeed.max():.1f} м/с")
    print(f"Середня швидкість у крейсері:  {cruise.groundSpeed.mean():.2f} м/с")
    print(f"Час польоту (відрив -> земля): {t_end:.1f} с")
    if dis_boot:
        print(f"Час arm -> disarm:             {dis_boot - arm_boot:.1f} с")
    print(f"Початкова координата:          {d['gps.lat'].iloc[0]:.7f}; {d['gps.lon'].iloc[0]:.7f}")
    print(f"Кінцева координата:            {la:.7f}; {lo:.7f}  (відхилення від цілі {err:.2f} м)")
    print(f"Максимальний roll:             {d.roll.abs().max():.1f} град.")
    print("Режими польоту:                ", " -> ".join(modes))
    print("Етапи (с від відриву): зліт 0-%.1f, горизонтальний до %.1f, посадка до %.1f" % (t_top, t_desc, t_end))

    # ---- графіки ----
    f = d[(d.s >= -4) & (d.s <= t_end + 6)]
    bounds = [0, t_top, t_desc, t_end]
    phases = list(zip(bounds[:-1], bounds[1:], ["Зліт", "Горизонтальний політ", "Посадка"]))

    def chart(col, title, ylabel, fname, ymax):
        fig, ax = plt.subplots(figsize=(9, 4.2), dpi=200)
        for i, (x0, x1, name) in enumerate(phases):
            if i % 2 == 0:
                ax.axvspan(x0, x1, color="#f0f2f5", lw=0)
            ax.text((x0 + x1) / 2, ymax * 0.96, name, ha="center", va="top", fontsize=10, color="#555")
        for x in bounds:
            ax.axvline(x, color="#bbb", lw=0.8, ls=(0, (3, 3)))
        ax.plot(f.s, f[col], color="#2a6fdb", lw=2)
        ax.set_xlim(-4, t_end + 6)
        ax.set_ylim(0, ymax)
        ax.set_xlabel("Час польоту автопілота від початку зльоту, с")
        ax.set_ylabel(ylabel)
        ax.set_title(title, loc="left", fontsize=12)
        ax.grid(axis="y", color="#d9d9d9", lw=0.6)
        ax.set_axisbelow(True)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        fig.tight_layout()
        fig.savefig(os.path.join(a.out, fname))
        plt.close(fig)

    chart("altitudeRelative", "Графік 1. Висота від часу", "Висота, м", "graph1_altitude.png", 34)
    chart("airSpeed", "Графік 2. Повітряна швидкість від часу", "Швидкість, м/с", "graph2_airspeed.png", 3.6)
    chart("groundSpeed", "Графік 3. Наземна швидкість від часу", "Швидкість, м/с", "graph3_groundspeed.png", 3.6)
    print("Графіки збережено в", a.out)


if __name__ == "__main__":
    main()
