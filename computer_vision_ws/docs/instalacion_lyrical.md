# Instalación en ROS 2 Lyrical
Ubuntu 26.04, Python del sistema 3.14. Probado localmente. Piero confirmó funcionamiento de A+B y localización del destinatario.

Requisitos previos, ROS 2 Lyrical instalado en /opt/ros/lyrical, Git, acceso a Internet para instalar dependencias y webcam accesible desde Linux.

## Obtener la entrega
En una carpeta destinada al proyecto, clona y entra al workspace. Si ya lo clonaste, entra en su computer_vision_ws/.

```bash
git clone --branch entrega-vision-ros2 https://github.com/pierogiomar070707/Computer_Vision-Piero.git
cd Computer_Vision-Piero/computer_vision_ws
bash scripts/instalar.sh lyrical
```

El instalador prepara paquetes Ubuntu, crea .venv_ros con acceso a los paquetes ROS del sistema, instala dependencias de A/B, descarga y verifica YuNet/SFace y compila robocup_vision. Necesita sudo para apt. Conserva el peso best.pt que acompaña la entrega.

Los comandos descargan la rama entrega-vision-ros2 de esta entrega. Después de incorporarla a main también podrás clonar la rama predeterminada.

## Comprobar y ejecutar
En cada terminal nueva, desde el workspace:

```bash
source scripts/entorno_vision.bash lyrical
python scripts/descargar_modelos_a.py --check
ros2 pkg executables robocup_vision
```

Deben aparecer camera_node, person_registry, object_search, vision_ab_demo y hri_vision_bridge. Continúa con [prueba A+B](prueba_a_b.md).

## Recompilar una actualización
Desde el workspace:

```bash
source /opt/ros/lyrical/setup.bash
source .venv_ros/bin/activate
python /usr/bin/colcon build --symlink-install --packages-select robocup_vision
source install/setup.bash
```

La versión de Python del entorno debe coincidir con la de ROS instalado. Si vienes de otro equipo, crea su entorno y compila allí.

## Dependencias y diagnóstico
Lyrical utiliza los requisitos comunes de A/B. El entorno local validado usa Python 3.14, OpenCV 4.14.0 y Ultralytics 8.4.220.

Si pip falla en Jetson, comprueba primero la instalación de torch/torchvision adecuada al JetPack del equipo. Si la cámara falla, comprueba `ls /dev/video*` y el índice de camera_node. Todos los nodos deben compartir ROS_DOMAIN_ID. Para pruebas entre equipos acuerda la configuración DDS y verifica el descubrimiento en esa red.
