# Localización del destinatario · A ampliado · AB-v0.7

No se crea un módulo D. A conserva registro/reconocimiento y añade **localización continua de un ID entre varios rostros**. El orquestador conserva el ID de quien pidió el objeto y solicita localizarlo después del agarre y regreso. La cámara sigue siendo la frontal compartida; no se utiliza la cámara de profundidad de C.

## 1. Qué aporta Visión y qué corresponde a otros equipos

| Información o acción | Responsable |
|---|---|
| Confirmar que se agarró el objeto | Garra/C; manual en nuestra demo. |
| Regresar a sala y confirmar llegada | Navegación; manual en nuestra demo. |
| Localizar al ID original y publicar su posición visual | A mediante `action=locate`. |
| Decidir giro, parada, aproximación y reacción ante pérdida | Orquestador y Navegación. La demo solo publica eventos diagnósticos. |
| Medir distancia, evitar obstáculos y detenerse a distancia de entrega | Navegación con sensores y calibración acordados; no se deduce de RGB. |
| Avisar y entregar físicamente, confirmar entrega | HRI/Garra bajo coordinación del orquestador real. No implementado aquí. |

Reconocer un rostro no confirma que el robot esté cerca ni que pueda entregar. La observación visual es un insumo para el control, no una orden de velocidad ni una autorización de entrega.

## 2. Solicitud ROS de localización

En `/vision/person_request`, `std_msgs/msg/String`, JSON en `data`:

```json
{"request_id":"destinatario-001","action":"locate","person_id":"invitado_1","timeout_sec":90.0}
```

`person_id` debe existir en el registro A. `locate` siempre es continuo: omitir `continuous` equivale a `true`; enviar `false` se rechaza. No cambia el comportamiento de `register` ni de `recognize`: esas operaciones siguen requiriendo un solo rostro visible. `timeout_sec` debe ser positivo y finito; si se omite usa `request_timeout` de A. Para cancelar, publicar `action=cancel` con el mismo ID de solicitud.

A compara cada rostro con el ID buscado y con otras identidades registradas mediante umbral y margen. Otros rostros no coincidentes no impiden localizar al destinatario. Si **dos rostros coinciden con ese mismo ID**, responde `ambiguous` y no elige al mayor, al más cercano ni a uno al azar. No publica las identidades de todos los presentes: solo el estado del objetivo solicitado.

Se exigen `confirmation_frames` confirmaciones consecutivas y coherencia espacial: superposición de cajas al menos `location_iou` (0.20), sin separaciones mayores que `location_max_gap` (1 s). Una pérdida, ambigüedad o salto de caja reinicia. Esto es una heurística de continuidad facial, no seguimiento corporal completo ni garantía de identidad. Requiere rostros visibles y suficiente tamaño/calidad; no reconoce a la persona de espaldas por su ropa.

## 3. Observaciones continuas

Respuesta en `/vision/person_result` con los mismos IDs y `status=observation`:

| `observation_state` | Significado |
|---|---|
| `recognized` | Un único candidato al ID buscado, confirmado temporalmente. |
| `unconfirmed` | Un candidato que todavía reúne confirmaciones. |
| `not_visible` | No se detectan rostros. |
| `not_matched` | Hay rostros pero ninguno coincide con calidad suficiente. |
| `ambiguous` | Varios candidatos coinciden con el mismo ID buscado. |

Todas las observaciones de `locate` incluyen `frame_id`, `stamp`, `image_size`, `face_count`, `target_count`, `reason` y `confirmations`. Solo `recognized` incluye `person_name`, `similarity`, `bbox`, `center` y `horizontal_offset` de uso visual. Si deja de confirmarse el objetivo, no conserva la geometría anterior como si fuera actual ni mantiene su etiqueta sobre otra persona.

Ejemplo ilustrativo, sin representar una prueba física:

```json
{"request_id":"destinatario-001","action":"locate","person_id":"invitado_1","person_name":"Piero","timeout_sec":90.0,"continuous":true,"status":"observation","observation_state":"recognized","reason":"target_confirmed","confirmations":3,"face_count":2,"target_count":1,"similarity":0.71,"bbox":[100,80,200,210],"center":[150,145],"horizontal_offset":-0.5312,"image_size":{"width":640,"height":480},"frame_id":"c270_rgb","stamp":{"sec":1,"nanosec":0}}
```

`center` y `bbox` están en píxeles de la imagen original. `horizontal_offset=(center_x-width/2)/(width/2)`: negativo a la izquierda, cero centrado, positivo a la derecha. No son grados, radianes, metros ni coordenadas del mapa. No se deben convertir directamente en movimiento sin el control, límites y calibración de Navegación. El puntaje de similitud no es probabilidad garantizada de identidad.

Al vencer el plazo, A devuelve `completed/duration_elapsed`, aunque no haya visto al objetivo. Eso solo termina la sesión de inferencia. Cancelación → `cancelled`; fallo de cámara → `error/camera_no_frames`. No se emite `found` en `locate` y no se declara entrega.

## 4. Demo común: objeto en mano → destinatario

Si todas las terminales están cerradas, sigue el **paso 3** de [Integracion_A_B_Desde_El_ZIP.md](Integracion_A_B_Desde_El_ZIP.md), que ya incluye los parámetros nuevos. Mantén un solo orquestador `vision_ab_demo`, una cámara frontal, A y B. No ejecutes las demos individuales a la vez.

Primero realiza el flujo ya probado: registra a una sola persona, espera `registered`, confirma `llegada`, busca el objeto y espera `found`. Después, en la **terminal 1 del orquestador común**, ejecuta cada comando por separado:

```text
agarrado
```

Confirma a mano que el agarre habría terminado; no ejecuta la garra. Solo se admite después de `found` de B.

```text
regreso_sala
```

Confirma a mano el regreso de Navegación. No mueve al robot. Luego:

```text
localizar_destinatario --timeout 90
```

El ID **se toma del pedido original**: no se escribe otro ID ni otro nombre. Puedes mostrar varios rostros a la cámara en esta etapa; el registro sigue siendo uno a uno. El visor `/vision/person/image_annotated` dibuja la etiqueta del destinatario solo cuando está confirmado.

Al confirmarlo, la demo publica `stop_requested` en `/demo/vision_ab/recipient_event` y pasa a `recipient_visible`. Es una solicitud **simulada**, no un comando a Navegación. Para emular la confirmación de parada:

```text
detenido
```

Solo se admite si la localización sigue activa y el objetivo está confirmado y reciente. Pasa a `recipient_stopped`, pero A sigue infiriendo durante el plazo restante para mostrar si el objetivo se pierde. No confirma distancia de entrega ni ejecuta entrega. Si la persona desaparece, cambia de candidato o hay ambigüedad, esa confirmación ligada al objetivo deja de considerarse vigente. Esto no afirma que el robot se haya vuelto a mover: es el estado de nuestra prueba visual.

La demo considera vencida una observación tras `observation_timeout` (2 s por defecto), tanto por falta de observaciones nuevas como por antigüedad de su marca ROS. Filtra observaciones repetidas/atrasadas de la sesión de localización. No permite `detenido` basándose en una imagen vieja. Si vuelve a confirmarse el destinatario, se genera una nueva solicitud de parada simulada; no se inicia movimiento automáticamente.

Cancelar o terminar el plazo vuelve a `ready_recipient`, sin dar por entregado el objeto. Puedes repetir `localizar_destinatario --timeout 120`. El plazo no se renueva con cada coincidencia. El origen RGB sigue activo aunque el visor anotado conserve el último fotograma al finalizar.

## 5. Monitor y parámetros

Abre el monitor antes de localizar (tópico volátil):

```bash
cd "$HOME/computer_vision_ws" &&
source scripts/entorno_vision.bash &&
ros2 topic echo /demo/vision_ab/recipient_event --full-length
```

Eventos diagnósticos: `stop_requested`, `stopped_manual`, `target_lost`, `location_ended`. Incluyen IDs, razón, secuencia y `simulation=true`, `motion_command_sent=false`. No son interfaces definitivas de Navegación/Garra. El orquestador real debe usar los contratos de los equipos y las observaciones originales A. `location_ended` no confirma identidad actual ni entrega.

| Parámetro | Nodo | Inicial | Uso |
|---|---|---|---|
| `recognition_threshold` | A | 0.45 | Similitud mínima con el ID buscado. |
| `recognition_margin` | A | 0.05 | Diferencia mínima respecto de otras identidades registradas. |
| `confirmation_frames` | A | 3 | Confirmaciones de rostro consecutivas. |
| `location_iou` | A | 0.20 | Superposición mínima para continuidad de un candidato. |
| `location_max_gap` | A | 1 s | Gap máximo entre confirmaciones. |
| `recipient_timeout` | Demo común | 90 s | Plazo enviado al localizar, sustituible por `--timeout`. |
| `observation_timeout` | Demo común | 2 s | Vigencia de observaciones para el evento/confirmación de parada. |

Los parámetros de nodo se cambian en el bloque de arranque y requieren reiniciar ese nodo. Con varias caras la inferencia puede ser más lenta: calibra tamaño, iluminación, frecuencia, continuidad y vigencia con el hardware real. No bajes umbrales para forzar coincidencias sin comprobar personas distintas. Los relojes de cámara/A/orquestador deben estar coordinados, especialmente entre equipos.

## 6. Qué probar con la cámara para continuar

1. Completa registro→llegada→búsqueda de objeto. Comprueba que `agarrado` y `regreso_sala` son manuales y respetan el orden.
2. Localiza al destinatario; comprueba ID original, caja/centro, etiqueta y evento `stop_requested`. Usa `detenido` con la persona visible.
3. Haz que salga del encuadre. Debe quitar la etiqueta e invalidar la confirmación visual de parada; `detenido` debe rechazarse sin objetivo reciente.
4. Haz que regrese: exige nuevas confirmaciones y permite una nueva parada manual. Prueba otra persona sin el destinatario: no debe etiquetarla con el ID buscado.
5. Si tienes otra persona disponible, muestra ambas juntas después del registro individual. Debe localizar solo al destinatario. Si no puedes hacer esta prueba ahora, indícalo como pendiente.
6. Cancela y vuelve a localizar; prueba un plazo corto y comprueba `completed` sin entrega. Observa la posición izquierda/derecha en imagen y el signo de `horizontal_offset`.

Esta etapa demuestra localización visual y coordinación de eventos simulados. La integración física de parada, distancia, aproximación y entrega requiere Navegación, HRI y Garra. Registro/recognize de un rostro, B, y las demos anteriores siguen disponibles para diagnóstico. En la demo individual A también puedes probar `localizar invitado_1 --timeout 90` o `localizar ultimo --timeout 90`, sin activar el flujo del objeto; nunca ejecutes dos orquestadores sobre los mismos módulos durante una misión.

Para integrar movimiento real, acordar con Navegación cómo suspender el avance y confirmar parada ante pérdida del objetivo, observación vencida, finalización o fallo de Visión. La demo invalida la geometría y publica eventos; no implementa ese control físico.
