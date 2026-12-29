"""Lecturas del equipo para system-waybar y system-popup.

Todo sale de /proc y /sys, y la gráfica NVIDIA de NVML (libnvidia-ml, la misma biblioteca
que usa nvidia-smi). No se lanza ningún proceso, así que leer cada segundo no se nota.
Lo que no se puede leer queda en None y el resto sigue funcionando.
"""

import ctypes
import glob
import os
import re
import time

GIB = 1024 ** 3
# Desde qué valor se avisa y desde cuál es crítico. Temperaturas en °C, lo demás en %.
LIMITS = {"cpu_temp": (85, 93),   # el Ryzen 7 7700 se limita solo a 95 °C
          "gpu_temp": (80, 87),
          "ssd_temp": (70, 80),
          "memory": (80, 92),
          "disk": (85, 95)}


def level(kind, value):
    """"" si value es normal, "warning" o "critical" si pasa los límites de kind."""
    warning, critical = LIMITS[kind]
    if value is None or value < warning:
        return ""
    return "critical" if value >= critical else "warning"


def read(path):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return None


def hwmon_temp(*names):
    """Temperatura principal (°C) del primer sensor con uno de esos nombres.

    Se busca por nombre porque el número de hwmon cambia entre arranques.
    """
    for path in sorted(glob.glob("/sys/class/hwmon/hwmon*")):
        if read(f"{path}/name") in names:
            value = read(f"{path}/temp1_input")
            if value is not None:
                return int(value) / 1000
    return None


def cpu_name():
    match = re.search(r"^model name\s*:\s*(.+)$", read("/proc/cpuinfo") or "", re.M)
    if not match:
        return "Procesador"
    # "AMD Ryzen 7 7700 8-Core Processor" → "Ryzen 7 7700"
    return re.sub(r"\(R\)|\(TM\)|^AMD |^Intel |\s+\d+-Core Processor| CPU.*", "",
                  match[1]).strip()


def cpu_freq():
    """Frecuencia del hilo más rápido, en GHz."""
    values = [read(p) for p in
              glob.glob("/sys/devices/system/cpu/cpu[0-9]*/cpufreq/scaling_cur_freq")]
    return max((int(v) for v in values if v), default=0) / 1e6 or None


def cpu_times():
    """(ocupado, total) acumulado: primero el de toda la CPU y luego el de cada hilo."""
    times = []
    for line in (read("/proc/stat") or "").splitlines():
        if line.startswith("cpu"):
            # user nice system idle iowait irq softirq steal; guest ya va dentro de user.
            v = [int(n) for n in line.split()[1:9]]
            times.append((sum(v) - v[3] - v[4], sum(v)))
    return times


def memory():
    info = dict(re.findall(r"^(\w+):\s+(\d+)", read("/proc/meminfo") or "", re.M))
    total, swap = int(info["MemTotal"]) * 1024, int(info["SwapTotal"]) * 1024
    return {"used": total - int(info["MemAvailable"]) * 1024, "total": total,
            "swap_used": swap - int(info["SwapFree"]) * 1024, "swap_total": swap}


def disks():
    """Discos montados, uno por partición, sin las de arranque: [(punto, usado, total)].

    total es lo que puede llenar el usuario, para que el % sea el mismo que da df.
    """
    found = {}
    for line in (read("/proc/mounts") or "").splitlines():
        device, mount, fstype = line.split()[:3]
        # Los espacios vienen como \040.
        mount = re.sub(r"\\([0-7]{3})", lambda m: chr(int(m[1], 8)), mount)
        if (not device.startswith("/dev/") or fstype in ("vfat", "squashfs")
                or len(mount) >= len(found.get(device, mount + "/"))):
            continue  # los subvolúmenes de btrfs repiten partición: queda la ruta más corta
        found[device] = mount
    result = []
    for mount in sorted(found.values()):
        try:
            s = os.statvfs(mount)
        except OSError:
            continue
        used = (s.f_blocks - s.f_bfree) * s.f_frsize
        result.append((mount, used, used + s.f_bavail * s.f_frsize))
    return result


def uptime():
    return float((read("/proc/uptime") or "0").split()[0])


def net_bytes():
    """(interfaz, recibidos, enviados) de la ruta por defecto, o None sin conexión."""
    routes = [line.split() for line in (read("/proc/net/route") or "").splitlines()[1:]]
    routes = [r for r in routes if r[1] == "00000000" and r[7] == "00000000"]
    if not routes:
        return None
    iface = min(routes, key=lambda r: int(r[6]))[0]
    rx, tx = (read(f"/sys/class/net/{iface}/statistics/{d}_bytes") for d in ("rx", "tx"))
    return (iface, int(rx), int(tx)) if rx and tx else None


class Utilization(ctypes.Structure):
    _fields_ = [("gpu", ctypes.c_uint), ("memory", ctypes.c_uint)]


class Memory(ctypes.Structure):  # nvmlMemory_v2_t: no cuenta como usada la reservada
    _fields_ = [("version", ctypes.c_uint), ("total", ctypes.c_ulonglong),
                ("reserved", ctypes.c_ulonglong), ("free", ctypes.c_ulonglong),
                ("used", ctypes.c_ulonglong)]


class Gpu:
    """La primera gráfica NVIDIA."""

    def __init__(self):
        self.lib = self.handle = None
        self.name = "Gráfica"

    def open(self):
        lib = ctypes.CDLL("libnvidia-ml.so.1")
        if lib.nvmlInit_v2() != 0:
            return False
        handle = ctypes.c_void_p()
        if lib.nvmlDeviceGetHandleByIndex_v2(0, ctypes.byref(handle)) != 0:
            lib.nvmlShutdown()
            return False
        name = ctypes.create_string_buffer(96)
        if lib.nvmlDeviceGetName(handle, name, len(name)) == 0:
            self.name = re.sub(r"^NVIDIA |GeForce ", "", name.value.decode())
        self.lib, self.handle = lib, handle
        return True

    def get(self, function, value, *args):
        """Llama a una función de NVML que escribe en value. None si no está disponible."""
        if getattr(self.lib, function)(self.handle, *args, ctypes.byref(value)) != 0:
            return None
        return value.value if isinstance(value, ctypes.c_uint) else value

    def read(self):
        """Lectura actual, o None sin gráfica NVIDIA o sin driver."""
        try:
            if self.handle is None and not self.open():
                return None
            use = self.get("nvmlDeviceGetUtilizationRates", Utilization())
            if use is None:
                # Driver recargado o gráfica perdida: se vuelve a abrir en la próxima lectura.
                self.lib.nvmlShutdown()
                self.handle = None
                return None
            mem = self.get("nvmlDeviceGetMemoryInfo_v2",
                           Memory(version=ctypes.sizeof(Memory) | 2 << 24))
            temp = self.get("nvmlDeviceGetTemperature", ctypes.c_uint(), 0)
            power = self.get("nvmlDeviceGetPowerUsage", ctypes.c_uint())
            limit = self.get("nvmlDeviceGetEnforcedPowerLimit", ctypes.c_uint())
            fan = self.get("nvmlDeviceGetFanSpeed", ctypes.c_uint())
        except (OSError, AttributeError):
            return None
        return {"name": self.name, "usage": use.gpu,
                "temp": temp, "fan": fan,
                "power": None if power is None else power / 1000,
                "power_limit": None if limit is None else limit / 1000,
                "mem_used": mem and mem.used, "mem_total": mem and mem.total}


class Sampler:
    """Lecturas sucesivas. El uso de CPU y la red son la diferencia con la anterior."""

    def __init__(self):
        self.gpu = Gpu()
        self.cpu_name = cpu_name()
        self.mark()

    def mark(self):
        self.last = (time.monotonic(), cpu_times(), net_bytes())

    def sample(self):
        then, cpu0, net0 = self.last
        self.mark()
        now, cpu1, net1 = self.last
        usage = [100 * (b1 - b0) / (t1 - t0) if t1 > t0 else 0.0
                 for (b0, t0), (b1, t1) in zip(cpu0, cpu1)] or [0.0]
        down = up = None
        if net1:
            down = up = 0.0
            if net0 and net0[0] == net1[0] and now > then:
                down, up = (max(0, net1[i] - net0[i]) / (now - then) for i in (1, 2))
        return {"cpu": {"name": self.cpu_name, "usage": usage[0], "threads": usage[1:],
                        "temp": hwmon_temp("k10temp", "coretemp")},
                "gpu": self.gpu.read(), "memory": memory(), "down": down, "up": up}
