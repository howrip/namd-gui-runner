#!/bin/bash
# Запуск VMD с правильным окружением
# Использование:
#   ./run_vmd.sh                    # просто VMD
#   ./run_vmd.sh -e script.tcl      # VMD с Tcl-скриптом

# Путь к установке VMD (измените, если у вас другой)
VMD_DIR="/usr/local/lib/vmd"

# Выставляем переменные, которые обычно задаёт стартовый скрипт VMD
export VMDDIR="$VMD_DIR"
export LD_LIBRARY_PATH="$VMD_DIR:$LD_LIBRARY_PATH"
export TCL_LIBRARY="$VMD_DIR/scripts/tcl"
export LIBGL_ALWAYS_SOFTWARE=1

# Запускаем VMD, передавая все аргументы
exec vmd "$@"
