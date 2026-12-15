#!/bin/bash
# Міст MAVLink: контейнер (127.0.0.1:14550) -> QGroundControl у Windows (виконувати В КОНТЕЙНЕРІ)
source ~/fpv_lab7/scripts/env.sh
HOST_IP=$(getent hosts host.docker.internal | awk '{print $1}')
echo "QGC на Windows: $HOST_IP:14550"
mavproxy.py --master=udpin:127.0.0.1:14550 --out=udp:${HOST_IP}:14550 --daemon
