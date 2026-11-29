# Plan de integración · Visión A+B

Estado: AB-v0.7; A/B y demo común A→B confirmados por el usuario en Lyrical. Localización del destinatario implementada y pendiente de prueba física. Ver [ESTADO_VALIDACION.md](ESTADO_VALIDACION.md) para no confundir implementación con prueba física.

## 1. Arquitectura acordada

Un orquestador central coordina HRI, Visión, Navegación y Garra. Una sola cámara frontal publica `/camera/image_raw` durante la misión; A y B se suscriben mientras tienen pedidos. C utiliza la cámara de profundidad del brazo y está fuera de este workspace.

| Equipo | Entrada o evento | Responsabilidad |
|---|---|---|
| HRI | Conversación | Entregar nombre y pedido, juntos o en momentos diferentes. |
| Orquestador | Eventos de todos los equipos | Asignar IDs, conservar datos, iniciar operaciones y esperar resultados. |
| Visión A | Pedido de registro/reconocimiento | Asociar rostro a `person_id` y confirmar el resultado. |
| Navegación | Destino, inicio/parada de barrido | Desplazarse, medir el giro, informar llegada y fin de barrido. |
| Visión B | Clase solicitada | Buscar en imágenes y devolver detección con coordenadas en píxeles. |
| C/Garra | Orden de toma | Profundidad, localización final y agarre según su contrato. |

## 2. Etapas de trabajo y puntos de verificación

1. **A implementado:** motor facial, almacenamiento, nodo y demo ROS; documentación reproducible. Código y pruebas automáticas listos; pesos verificados e informe inicial satisfactorio del usuario en Lyrical. El usuario informó funcionamiento satisfactorio, incluidas las ampliaciones; falta documentar casos detallados y validar en Humble.
2. **A físico:** el usuario confirmó funcionamiento en Lyrical y autorizó avanzar a B. Queda completar el registro detallado de casos de aceptación y la prueba Humble.
3. **B mejorado:** implementados cancelación por ID, confirmación por varios fotogramas/cajas compatibles, plazo opcional y vigilancia de cámara. Por defecto busca sin límite general. Pruebas automáticas y prueba física confirmadas por el usuario; se autorizó pasar a A→B.
4. **A→B con cámara compartida:** implementados `integration_flow.py` y `vision_ab_demo`. Un único orquestador de prueba enlaza registro real, llegada manual y búsqueda real, con IDs, plazos, cancelación y resumen persona→objeto. Compilación y pruebas automáticas correctas; prueba física conjunta confirmada por el usuario. A/B no cambiaron su inferencia ni contratos.
5. **HRI real:** adaptar su clase `Vision` al JSON con `request_id`; alinear aliases de clases y políticas de error. El repositorio de HRI no fue modificado.
6. **Robot:** Navegación inicia giro al recibir `searching`, el orquestador solicita parada al recibir `found` y espera parada confirmada. Si Navegación informa giro completo sin detección, cancelar B y decidir otro punto/zona. Aproximación y agarre requieren su propio contrato y prueba física.

## 3. Contratos y capacidades disponibles

- Demo común: [Integracion_A_B_Desde_El_ZIP.md](Integracion_A_B_Desde_El_ZIP.md).

- A: [Orquestador_Real_Modulo_A.md](Orquestador_Real_Modulo_A.md).
- B: [Orquestador_Real_Modulo_B.md](Orquestador_Real_Modulo_B.md).
- Pruebas aisladas: [guía A](Modulo_A_Desde_El_ZIP.md) y [guía B](Modulo_B_Desde_El_ZIP.md).
- Handoff: [CONTEXTO_PARA_IA.md](CONTEXTO_PARA_IA.md).

El reconocimiento posterior no es el registro: requiere una operación nueva de A. El nombre es opcional porque HRI ya conserva nombre y bebida con el ID del invitado. A añade localización de un ID entre varios rostros; no identifica todo el grupo ni implementa personas en sofá, seguimiento corporal, posiciones en mapa o entrega automática.

## 4. Distribución

El ZIP incluye código, peso YOLO de B, licencias, documentación, tests y herramientas de descarga/empaquetado. Los modelos de A se incorporan si existen y pasan verificación; el manifest del ZIP informa si están incluidos. Sin ellos, ejecutar primero `scripts/descargar_modelos_a.py`. No empaquetar registros de personas, entornos virtuales ni build/install/log. Leer primero [LEEME_PRIMERO.md](LEEME_PRIMERO.md).

## 5. Ampliación: destinatario después del objeto

Implementado A locate y extensión de demo: found B → agarre manual → regreso manual → localizar al ID original → solicitud de parada simulada → confirmación manual con observación vigente. Guía: [Localizacion_Destinatario.md](Localizacion_Destinatario.md). Próxima comprobación: localizar/pérdida/recuperación entre personas, vigencia y cancelación. Luego adaptar HRI real y validar Navegación/Garra. Se conserva la separación de responsabilidades: A aporta geometría RGB; Navegación resuelve distancia y control; C/Garra y HRI ejecutan la entrega.
