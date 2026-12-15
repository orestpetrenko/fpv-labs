# Лабораторна робота №7. Телеметрія і MAVLink (варіант 42)

Gazebo Sim + ArduPilot SITL + QGroundControl. Дрон виконує автоматичну місію (зліт, політ до точки, посадка),
QGroundControl зберігає телеметрію (`.tlog` і `.csv`), після польоту дані аналізуються скриптом на Python.

## Завдання варіанта 42

| Параметр | Значення |
|---|---|
| Висота зльоту H | 30 м |
| Горизонтальна швидкість V | 3 м/с |
| Цільова точка (WGS 84) | -35.3631066; 149.1638863 |
| WPNAV_SPEED = 100·V | 300 см/с. У ArduCopter 4.8.0-dev параметр називається **WP_SPD** і задається в м/с, тому ставимо `WP_SPD = 3` |

Початкове положення моделі, світ Gazebo і параметри місії не змінювались.

## Що в теці

```
lab_7/
├── Dockerfile              образ fpv-lab2 (Gazebo Harmonic, ArduPilot SITL, ROS 2 Humble, MAVProxy)
├── run_container.sh        запуск контейнера fpv7 (виконувати на хості)
├── scripts/
│   ├── env.sh              змінні середовища (виконується в контейнері)
│   ├── start_sim.sh        запуск Gazebo + ArduPilot SITL (в контейнері)
│   └── start_qgc_link.sh   міст MAVLink з контейнера до QGroundControl (в контейнері)
├── mission/                план місії QGroundControl (lab7_var42.plan)
├── telemetry/              збережені файли польоту: .tlog і .csv
├── analysis/
│   └── analyze_telemetry.py   аналіз телеметрії, таблиця показників і 3 графіки
└── graphs/                 графіки висоти, повітряної і наземної швидкості
```

## Що потрібно

- Windows 10/11 з WSL 2 (Ubuntu 22.04) і Docker Desktop;
- QGroundControl для Windows (https://docs.qgroundcontrol.com/);
- для аналізу: Python 3 з пакетами `pandas`, `matplotlib`, `numpy`, `pymavlink`
  (`pip install pandas matplotlib numpy pymavlink`).

Перевірено на Windows 10 22H2, Docker Desktop, QGroundControl Daily v5.2.0-dev, ArduCopter V4.8.0-dev, Gazebo Harmonic 8.16.0.

## Запуск з нуля

Якщо скрипти не запускаються (немає прав), виконайте: `chmod +x run_container.sh scripts/*.sh`.

1. **Образ.** Один раз зібрати образ із цієї теки (триває довго, потрібен інтернет):
   ```
   cd lab_7
   docker build -t fpv-lab2 .
   ```
2. **Вікно Ubuntu №1** – контейнер (не закривати до кінця):
   ```
   cd lab_7
   ./run_container.sh
   ```
3. **Вікно Ubuntu №2** – симуляція:
   ```
   docker exec -it fpv7 bash
   cd ~/fpv_lab7
   ./scripts/start_sim.sh
   ```
   Дочекатися, поки відкриється Gazebo з дроном (1–2 хв) і в журналі з’явиться `Flight battery 100 percent`.
4. **Вікно Ubuntu №3** – міст до QGroundControl:
   ```
   docker exec -it fpv7 bash
   cd ~/fpv_lab7
   ./scripts/start_qgc_link.sh
   ```
   MAVProxy усередині контейнера віддає MAVLink лише на `127.0.0.1:14550`, цей скрипт пересилає потік на Windows
   (`host.docker.internal`, UDP 14550). У Linux без Docker Desktop додайте до `docker run` параметр
   `--add-host=host.docker.internal:host-gateway`.
5. **QGroundControl** (Windows): запустити, дочекатися підключення дрона (статус Ready, режим Stabilize).
   Якщо Windows питає про брандмауер, дозволити доступ для приватних мереж.

## Налаштування QGroundControl

1. Application Settings → General → **Application Load/Save Path** – тека для журналів.
2. Application Settings → Telemetry → Logging: увімкнути **Save log after each flight** і **Save CSV log of telemetry data**.
3. (Бажано) Application Settings → Telemetry → Stream Rates: для Position, Extended Status, Extra 1, Extra 2 поставити 10 Гц.
4. Vehicle Setup → Parameters: **WP_SPD = 3** (м/с). У старіших прошивках `WPNAV_SPEED = 300`.
5. Plan: відкрити `mission/lab7_var42.plan` (кнопка Open) або створити місію вручну:
   Takeoff (30 м) → Waypoint (-35.3631066; 149.1638863; 30 м) → Land (ті самі координати). Натиснути **Upload**.

## Виконання місії

Fly View → Arm → Start Mission. Дрон перейде в режим AUTO, набере 30 м, полетить до цілі зі швидкістю 3 м/с і сяде,
після посадки автопілот сам вимкне мотори (disarmed).

Зупинка: закрити вікна №3 і №2, а вікно №1 з контейнером – останнім.

## Аналіз телеметрії

```
python3 analysis/analyze_telemetry.py \
    --csv telemetry/2026-12-15_22-47-55_vehicle1.csv \
    --tlog "telemetry/2026-12-15 22-14-49.tlog" \
    --out graphs
```

Скрипт виводить показники для таблиці результатів і зберігає три графіки в теку `graphs/`.

Симуляція йде повільніше за реальний час, тому час у CSV (годинник комп’ютера) не збігається з часом польоту.
Скрипт перераховує його за міткою `time_boot_ms` з `.tlog` (час автопілота).

## Результати польоту (варіант 42)

| Показник | Значення |
|---|---|
| Час зльоту (0 → 30 м) | 13,7 с |
| Найбільша висота | 30,0 м |
| Найбільша швидкість | 3,0 м/с (повітряна й наземна) |
| Час польоту | 105,6 с (від відриву до торкання); 112 с від arm до disarm |
| Початкова координата | -35.3632621; 149.1652374 |
| Кінцева координата | -35.3631066; 149.1638863 |
| Максимальний roll | 8,0° |
| Режими польоту | STABILIZE → GUIDED → AUTO |
| Arm до і після | disarmed → armed → disarmed |

Фактичні висота, швидкість і кінцеві координати збігаються із завданням.
