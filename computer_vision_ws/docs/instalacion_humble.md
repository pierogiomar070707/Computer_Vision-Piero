# Instalación en ROS 2 Humble
Ubuntu 22.04, Python del sistema 3.10. Adaptación incluida. Validación de esta entrega en Humble pendiente. En Jetson verifica arquitectura, JetPack y la instalación de PyTorch compatible antes de instalar las dependencias.

Requisitos previos, ROS 2 Humble instalado en /opt/ros/humble, Git, acceso a Internet para instalar dependencias y webcam accesible desde Linux.

## Obtener la entrega
En una carpeta destinada al proyecto, clona y entra al workspace. Si ya lo clonaste, entra en su computer_vision_ws/.

```bash
git clone --branch entrega-vision-ros2 https://github.com/pierogiomar070707/Computer_Vision-Piero.git
cd Computer_Vision-Piero/computer_vision_ws
bash scripts/instalar.sh humble
```

El instalador prepara paquetes Ubuntu, crea .venv_ros con acceso a los paquetes ROS del sistema, instala dependencias de A/B, descarga y verifica YuNet/SFace y compila robocup_vision. Necesita sudo para apt. Conserva el peso best.pt que acompaña la entrega.

Los comandos descargan la rama entrega-vision-ros2 de esta entrega. Después de incorporarla a main también podrás clonar la rama predeterminada.

## Comprobar y ejecutar
En cada terminal nueva, desde el workspace:

```bash
source scripts/entorno_vision.bash humble
python scripts/descargar_modelos_a.py --check
ros2 pkg executables robocup_vision
```

Deben aparecer camera_node, person_registry, object_search, vision_ab_demo y hri_vision_bridge. Continúa con [prueba A+B](prueba_a_b.md).

## Recompilar una actualización
Desde el workspace:

```bash
source /opt/ros/humble/setup.bash
source .venv_ros/bin/activate
python /usr/bin/colcon build --symlink-install --packages-select robocup_vision
source install/setup.bash
```

La versión de Python del entorno debe coincidir con la de ROS instalado. Si vienes de otro equipo, crea su entorno y compila allí.

## Dependencias y diagnóstico
Humble utiliza numpy<2 y opencv-python==4.11.0.86 para la preparación de cv_bridge. Esas restricciones están aplicadas en el instalador.

Si pip falla en Jetson, comprueba primero la instalación de torch/torchvision adecuada al JetPack del equipo. Si la cámara falla, comprueba `ls /dev/video*` y el índice de camera_node. Todos los nodos deben compartir ROS_DOMAIN_ID. Para pruebas entre equipos acuerda la configuración DDS y verifica el descubrimiento en esa red.
