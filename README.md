<div align="center">

# Estado del sistema para Waybar

Botón para Waybar (Hyprland) que abre un panel con el estado del equipo: CPU, GPU, RAM, discos y red.

![Python 3](https://img.shields.io/badge/Python-3-5E81AC?logo=python&logoColor=white)
![GTK 4](https://img.shields.io/badge/GTK-4-5E81AC?logo=gtk&logoColor=white)
![Hyprland](https://img.shields.io/badge/Hyprland-Wayland-5E81AC?logo=hyprland&logoColor=white)
![Licencia MIT](https://img.shields.io/badge/Licencia-MIT-5E81AC)

<p><img src="docs/images/popup.png" alt="Panel con el uso y la temperatura de CPU y GPU, la memoria, los discos y la red" width="330"></p>

<p><img src="docs/images/panel.png" alt="Botón «Sistema» en la barra de Waybar"></p>

</div>

> **Proyecto personal.** Lo hice para mí y para mi propio equipo (CachyOS con Hyprland, Ryzen 7 7700 y RTX 5060 Ti); solo lo he probado ahí.

## Características

- **Un botón compacto en la barra**, que cambia de color si la temperatura de la CPU o la GPU, o el uso de RAM, pasan sus límites.
- **Resumen al pasar el cursor**: uso y temperatura de CPU y GPU, VRAM y RAM.
- **Panel en vivo** al hacer clic, cada segundo:
  - CPU: uso total y por hilo, temperatura, frecuencia del hilo más rápido y carga media de 1 minuto.
  - GPU: uso, temperatura, consumo, ventilador y VRAM.
  - RAM y swap, espacio de los discos, temperatura del NVMe, velocidad de red y tiempo encendido.
- **Avisos por color** en el panel: amarillo o rojo en las temperaturas, la RAM y los discos.
- **Lecturas ligeras**: los datos salen directamente de `/proc`, `/sys` y NVML, sin lanzar otros programas.

## Stack tecnológico

| Parte | Tecnología |
|-------|------------|
| Lenguaje | Python 3, sin dependencias de pip |
| Panel | GTK 4 (PyGObject) y gtk4-layer-shell |
| Datos del sistema | `/proc` y `/sys` |
| Datos de la GPU | NVML (`libnvidia-ml`) mediante `ctypes` |
| Integración | Módulo `custom` de Waybar con salida JSON; `hyprctl` para colocar el panel |
| Instalador | Shell POSIX |

## Requisitos

- Hyprland y Waybar.
- Python 3.
- Para el panel: `sudo pacman -S python-gobject gtk4 gtk4-layer-shell`.
- Para la GPU: una gráfica NVIDIA con su driver (`nvidia-utils`). Sin ella, esa parte no aparece.
- Para el botón **Abrir btop**: `btop` y `ghostty`.
- La fuente JetBrainsMono Nerd Font (los íconos son glifos de Nerd Fonts).

## Instalación

1. Desde la carpeta del proyecto, ejecuta `./install.sh`. Copia el módulo a `~/.local/share/system-waybar`.
2. En `~/.config/waybar/config.jsonc`, añade `"custom/system"` a `modules-right` y pega el bloque de [`waybar/config.jsonc`](waybar/config.jsonc). Los estilos opcionales están en [`waybar/style.css`](waybar/style.css).
3. Recarga Waybar: `pkill -x -SIGUSR2 waybar`.

Para actualizar, repite los pasos 1 y 3.

## Uso

Haz clic en el módulo para abrir el panel. Se cierra con Esc o con un clic fuera. **Abrir btop** lo cierra y abre btop en Ghostty.

## Ajustes

| Qué | Dónde |
|-----|-------|
| Límites de los avisos | `LIMITS` en `src/system_stats.py` |
| Texto e intervalo de la barra | `TEXT` e `INTERVAL` en `src/system-waybar` |
| Programa que abre el botón | `MONITOR` en `src/system-popup` (el texto del botón está en `build`) |

| Aviso | Amarillo | Rojo |
|-------|----------|------|
| Temperatura de CPU | 85° | 93° |
| Temperatura de GPU | 80° | 87° |
| Temperatura del NVMe | 70° | 80° |
| RAM | 80 % | 92 % |
| Disco | 85 % | 95 % |

## Estructura

| Archivo | Función |
|---------|---------|
| `src/system_stats.py` | Lecturas, compartidas por el módulo y el panel |
| `src/system-waybar` | Módulo continuo de Waybar |
| `src/system-popup` | Panel de detalle (GTK 4 + gtk4-layer-shell) |

La RAM usada es la total menos la disponible, así que no cuenta la caché.

## Solución de problemas

| Síntoma | Solución |
|---------|----------|
| El módulo no aparece | Ejecuta `~/.local/share/system-waybar/system-waybar --once` para ver su salida. |
| El clic no abre el panel | Ejecuta `~/.local/share/system-waybar/system-popup` en una terminal para ver el error. |
| La GPU desapareció tras actualizar el driver | Reinicia el equipo: el driver cargado y la biblioteca son de versiones distintas. |
| Un ícono sale como un cuadro | La fuente de la barra no es una Nerd Font. |

## Desinstalación

Quita `"custom/system"` y su bloque de la config de Waybar, recárgala y borra los archivos:

```sh
rm -r ~/.local/share/system-waybar
```

## Licencia

MIT. Consulta [LICENSE](LICENSE).
