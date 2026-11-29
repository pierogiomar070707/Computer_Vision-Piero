# Visión A y B con el orquestador HRI

Carga primero tu distribución con `export VISION_ROS_DISTRO=lyrical` o `export VISION_ROS_DISTRO=humble`. Usa el entorno `.venv_ros` del workspace. Para una primera instalación sigue los pasos 1 y 2 de [Integracion_A_B_Desde_El_ZIP.md](Integracion_A_B_Desde_El_ZIP.md).

## Compilar la actualización

```bash
cd "$HOME/computer_vision_ws" &&
source /opt/ros/"$VISION_ROS_DISTRO"/setup.bash &&
source .venv_ros/bin/activate &&
python /usr/bin/colcon build --symlink-install --packages-select robocup_vision
```

## Arrancar Visión

En terminales separadas, inicia **cámara, A y B** usando las terminales 2, 3 y 4 de la [guía A+B](Integracion_A_B_Desde_El_ZIP.md). Añade `-p publish_person_in_front:=true` al comando de A, después de `--ros-args`. Para la primera integración, usa un `data_dir` de prueba dedicado a HRI. A guarda cada cara bajo el ID recibido, por ejemplo `invitado_1`. El nombre lo conserva HRI.

Abre otra terminal para el puente que conecta el orquestador real con A/B:

```bash
cd "$HOME/computer_vision_ws" &&
source scripts/entorno_vision.bash &&
ros2 run robocup_vision hri_vision_bridge
```

Para la prueba conjunta con HRI, arranca su orquestador real con el simulador de Visión deshabilitado. Usa el mismo `ROS_DOMAIN_ID` en todas las terminales. El orquestador de la demo de Visión queda reservado para la prueba independiente descrita en la guía A+B.

El puente devuelve el ID en `/vision/persona_registrada` al completar el registro y la clase exacta en `/detected_object` al confirmar la detección. En ambos casos conserva la correlación del pedido interno y da 29 s a Visión para responder dentro de los 30 s de HRI. A publica el ID del rostro confirmado más centrado dentro de la mitad central de la imagen en `/vision/persona_al_frente`. Durante el registro se prioriza la captura de muestras. La posición del detector B sigue expresada en píxeles.

## Bloquear la entrega sin confirmación del invitado

En una copia del repositorio actual **Human-Robot-Interaction** del equipo, desde la raíz del repositorio:

```bash
git apply --check "$HOME/computer_vision_ws/HRI_Entrega_Confirmada.patch" &&
git apply "$HOME/computer_vision_ws/HRI_Entrega_Confirmada.patch"
```

Recompila e inicia el orquestador desde el workspace de HRI. Con el parche, al vencer los 30 s se publica entrega pendiente en `/orquestador/estado` y se detiene la secuencia de esa prueba antes de ordenar la entrega o pasar al siguiente invitado.

## Comprobar en ROS

En cada terminal de monitoreo carga `source /opt/ros/"$VISION_ROS_DISTRO"/setup.bash`. Observa `ros2 topic echo /vision/persona_al_frente` y, en otra terminal, `ros2 topic echo /garra/entregar`. Para la prueba usa Garra simulada.

1. Registra a dos invitados con IDs distintos y completa la búsqueda de un pedido para `invitado_1`.
2. Al volver a la sala, muestra primero a `invitado_2` en el centro. Comprueba que aparece su ID y que el tópico de entrega sigue sin mensajes.
3. Muestra a `invitado_1` dentro del plazo. Comprueba que aparece su ID y llega la orden de entrega.
4. Repite dejando vencer el plazo. Comprueba el estado de entrega pendiente con `ros2 topic echo /orquestador/estado` y verifica que no se publicó la orden de entrega.
