#!/bin/bash
# Запуск контейнера з образу fpv-lab2 (Gazebo + ArduPilot SITL) з вікном Gazebo (WSLg) і GPU.
# Тека лабораторної (де лежить цей скрипт) підключається в контейнер як /home/student/fpv_lab7.
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
docker run -it --rm --name fpv7 \
  --shm-size=1g \
  --device /dev/dxg \
  -v /usr/lib/wsl:/usr/lib/wsl \
  -v /tmp/.X11-unix:/tmp/.X11-unix \
  -v /mnt/wslg:/mnt/wslg \
  -v "$DIR":/home/student/fpv_lab7 \
  -e DISPLAY="$DISPLAY" \
  -e WAYLAND_DISPLAY="$WAYLAND_DISPLAY" \
  -e XDG_RUNTIME_DIR="$XDG_RUNTIME_DIR" \
  -e PULSE_SERVER="$PULSE_SERVER" \
  -e LD_LIBRARY_PATH=/usr/lib/wsl/lib \
  -e MESA_D3D12_DEFAULT_ADAPTER_NAME=NVIDIA \
  fpv-lab2
