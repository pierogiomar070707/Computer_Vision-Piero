# Prueba A+B con cámara compartida
Completa primero la guía de instalación de tu distribución. Abre una terminal por bloque, entra en computer_vision_ws/ y carga el entorno en cada una. El helper detecta ROS si hay una sola distribución. Con varias, agrega lyrical o humble al comando source.

## Terminal 1 · Orquestador de prueba
```bash
source scripts/entorno_vision.bash
ros2 run robocup_vision vision_ab_demo
```

## Terminal 2 · Cámara
```bash
source scripts/entorno_vision.bash
ros2 run robocup_vision camera_node --ros-args -p camera_index:=0
```

Para /dev/video2 usa camera_index:=2. Mantén una sola captura para esta webcam.

## Terminal 3 · Módulo A
```bash
source scripts/entorno_vision.bash
ros2 run robocup_vision person_registry --ros-args   -p input_topic:=/camera/image_raw   -p "model_dir:=$PWD/src/robocup_vision/models"   -p "data_dir:=$HOME/.local/share/robocup_vision/prueba_ab_01"
```

Este data_dir almacena las identidades de tu prueba. Para recuperar registros al reiniciar, usa la misma carpeta.

## Terminal 4 · Módulo B
```bash
source scripts/entorno_vision.bash
ros2 run robocup_vision object_search --ros-args   -p "model_path:=$PWD/src/robocup_vision/models/best.pt"   -p input_topic:=/camera/image_raw -p confidence:=0.45
```

## Terminal 5 · Visor
```bash
source scripts/entorno_vision.bash
ros2 run rqt_image_view rqt_image_view
```

| Momento | Tópico que debes seleccionar en el visor |
|---|---|
| Comprobar cámara | /camera/image_raw |
| Registro, reconocimiento o localizar_destinatario | /vision/person/image_annotated |
| Buscar objeto | /detections/image_annotated |

El selector del visor se cambia manualmente al pasar de B a localizar al destinatario. En localización verás el estado locate y el ID buscado, y al confirmar coincidencia aparecerán el nombre y la caja verde. Una operación terminada puede dejar el último fotograma en el visor.

## Secuencia en la terminal 1
Escribe cada línea por separado, esperando la respuesta indicada.

1. `registrar_id invitado_1 Piero --timeout 60`. Muestra un rostro y espera Registro confirmado.
2. `llegada`. Confirma manualmente que el robot habría llegado.
3. `buscar spoon --timeout 60`. Muestra la cuchara y espera found.
4. `agarrado`. Confirma manualmente el agarre.
5. `regreso_sala`. Confirma manualmente el regreso.
6. `localizar_destinatario --timeout 90`. Cambia el visor a /vision/person/image_annotated y muestra al destinatario.
7. Al recibir recognized y stop_requested, escribe `detenido` para confirmar la parada manual.

Usa `estado` para consultar la etapa y `cancelar` para cerrar una operación activa. Espera su resultado antes de iniciar otra. El plazo de localizar finaliza con completed, y puedes repetirlo.

## Otros experimentos
Tras registrar a la persona puedes probar `reconocer Piero --continuo --timeout 60`. B permite `buscar spoon --continuo --timeout 60 --confidence 0.35`. Ejecuta un pedido a la vez.

Para varios invitados usa `pedido invitado_1 bottle` y `pedido invitado_2 redbull` después de registrar ambos IDs. Tras llegada, `siguiente` atiende el primero. Completa agarre, regreso, localización y detenido. `entregado` confirma manualmente su entrega y permite atender al siguiente. Los ejemplos completos están en [la guía A+B](../Integracion_A_B_Desde_El_ZIP.md).

Si una orden se rechaza, lee el mensaje de la terminal 1. localizar_destinatario requiere found de B, agarrado y regreso_sala en ese orden. Si aparece camera_no_frames, verifica el video original y que A utiliza el mismo input_topic y dominio ROS.

## Monitor opcional
```bash
source scripts/entorno_vision.bash
ros2 topic echo /vision/person_result --full-length
```

Durante localización aparecerán action=locate, status=observation y el estado del objetivo. Al terminar las pruebas usa cancelar, espera confirmación y cierra las terminales con Ctrl+C.
