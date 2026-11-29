# Visión A+B en ROS 2
Entrega del 29 de noviembre de 2026, probada localmente en ROS 2 Lyrical. El mismo paquete incluye instrucciones para ROS 2 Humble, pendiente de validación de esta entrega.

| Componente | Función |
|---|---|
| camera_node | Publica imagen frontal en /camera/image_raw |
| person_registry · A | Registra, reconoce y localiza personas por identidad facial |
| object_search · B | Busca una clase del modelo YOLO y confirma detección |
| vision_ab_demo | Permite emular pedidos y eventos de misión desde terminal |
| hri_vision_bridge | Traduce los tópicos de texto de HRI al protocolo JSON de A/B |

## Instalación y prueba
1. Instala ROS 2 correspondiente a tu Ubuntu y elige [Lyrical](docs/instalacion_lyrical.md) o [Humble](docs/instalacion_humble.md).
2. Ejecuta la [prueba A+B por terminales](docs/prueba_a_b.md).
3. Consulta [integración con los equipos](docs/integracion_equipos.md) para reemplazar la demo por el orquestador central.
4. Lee [validación](docs/validacion.md) y [modelos](docs/modelos.md).

El workspace contiene un paquete ament_python. Clona el repositorio y ejecuta colcon desde computer_vision_ws/. Los modelos faciales se descargan de OpenCV Zoo con verificación. El peso de objetos best.pt acompaña el código.

## Documentación detallada
Las guías heredadas conservan los ejemplos de comandos, parámetros y contratos. Para una instalación desde GitHub comienza con docs/instalacion_lyrical.md o docs/instalacion_humble.md.

- [Demo A+B y cola de invitados](Integracion_A_B_Desde_El_ZIP.md)
- [Localización del destinatario](Localizacion_Destinatario.md)
- [Contrato A](Orquestador_Real_Modulo_A.md)
- [Contrato B](Orquestador_Real_Modulo_B.md)
- [Puente HRI](Integracion_HRI_Vision.md)

A mantiene los registros entre reinicios en data_dir. La demo conserva la cola de pedidos durante su sesión. La localización entrega cajas y centros en píxeles. La distancia y las acciones de movimiento requieren integración con Navegación y Garra.
