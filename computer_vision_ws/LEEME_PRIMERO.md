> Documentación histórica. Para esta entrega comienza en [README.md](README.md), [validación actual](docs/validacion.md) y [contratos de integración](docs/integracion_equipos.md).

# Visión A+B · Punto de entrada para una persona o una IA

Para ejecutar la actualización de Milo en este PC con Lyrical, consulta [la guía de arranque A+B](Integracion_A_B_Desde_El_ZIP.md), [la conexión con HRI](Integracion_HRI_Vision.md) y [los resultados de validación](ESTADO_VALIDACION.md).

Versión de la entrega anterior: `AB-v0.7 (A-v0.5 / B-v0.1 / demo común v0.2)`, 27-11-2026. Este paquete es una entrega de desarrollo para validar la localización del destinatario tras A→B; no es una certificación del robot integrado.

## Qué entrega este equipo

- **A:** recibe pedidos ROS de registro o reconocimiento facial; asocia muestras SFace a un `person_id` de texto y devuelve estados con `request_id`. Guarda registros entre reinicios.
- **B:** busca clases con YOLO, confirma en varios fotogramas y admite cancelación y plazo opcional. El usuario confirmó también las mejoras de B (AB-v0.5) en su equipo Lyrical.
- **C:** cámara con profundidad y agarre del brazo. Está fuera de esta entrega.
- Un único publicador de cámara frontal alimenta A y B. Los nodos visuales no ordenan movimientos.
- `person_demo` y `search_demo` son orquestadores de prueba independientes. En el robot se reemplazan por **un solo orquestador central**; no son el flujo completo de la misión.

## Orden de lectura

| Necesidad | Documento |
|---|---|
| Probar A→B con una sola demo, desde terminales cerradas | [Integracion_A_B_Desde_El_ZIP.md](Integracion_A_B_Desde_El_ZIP.md) |
| Localizar al destinatario tras objeto, regreso y parada manual | [Localizacion_Destinatario.md](Localizacion_Destinatario.md) |
| Instalar y probar A, desde cero | [Modulo_A_Desde_El_ZIP.md](Modulo_A_Desde_El_ZIP.md) |
| Instalar y probar B | [Modulo_B_Desde_El_ZIP.md](Modulo_B_Desde_El_ZIP.md) |
| Conectar el orquestador real con A | [Orquestador_Real_Modulo_A.md](Orquestador_Real_Modulo_A.md) |
| Conectar el orquestador real con B | [Orquestador_Real_Modulo_B.md](Orquestador_Real_Modulo_B.md) |
| Retomar el trabajo con IA | [CONTEXTO_PARA_IA.md](CONTEXTO_PARA_IA.md) |
| Evidencia y pruebas pendientes | [ESTADO_VALIDACION.md](ESTADO_VALIDACION.md) |
| Relación con los otros equipos y próximas etapas | [Plan_Integracion_Vision_A_B.md](Plan_Integracion_Vision_A_B.md) |

## Qué NO asumir al recibir este ZIP

El código de A compila y tiene pruebas automáticas. El usuario informó una prueba inicial satisfactoria en Lyrical; faltan pruebas detalladas de aceptación y Humble. Los pesos YuNet/SFace ya se verificaron localmente y se incluyen en esta versión del ZIP. El ZIP puede incluir los pesos si se generó después de descargarlos; `scripts/descargar_modelos_a.py --check` determina su disponibilidad.

No necesitas micrófono, Ollama, HRI, Navegación ni Garra para probar A y B con las demos. Las confirmaciones automáticas de un simulador de otros equipos no demuestran que la visión real funcione.

Los registros reales de personas no se distribuyen. Cada receptor genera sus propios registros con personas que participan en la prueba. Los IDs `invitado_1` y `invitado_2` identifican participantes de una misión: usa un `data_dir` distinto para otra misión si esos IDs corresponden a otras personas.

## Registro y tiempo de prueba

`registrar Piero --timeout 60` y `registrar_id invitado_1 Piero --timeout 60` son dos alternativas del mismo registro. La primera genera el ID y la segunda permite elegirlo; no ejecutes ambas para duplicar una persona. Para reconocer, usa `reconocer ultimo --timeout 90` o el ID impreso. El nombre no sustituye al ID. Sin `--timeout`, A usa el plazo general de arranque. Los ejemplos completos y la diferencia entre plazo, muestras y falta de cámara están en los pasos 6–8 de la guía A.

## Actualizar un registro existente

Usa `registrar_id invitado_1 Piero --timeout 60` de nuevo para actualizar el mismo ID. Solo se reemplaza al completar correctamente; cancelar, timeout o error conservan el anterior. La demo indica **Registro actualizado** y ROS devuelve `registered` con `updated_existing=true`. El almacenamiento mantiene un único registro por `person_id`, con varias muestras dentro de ese registro.

## Reconocimiento puntual y continuo (A-v0.4)

`reconocer invitado_1 --timeout 90` termina en cuanto confirma a la persona (`found`). `reconocer invitado_1 --continuo --timeout 90` mantiene inferencia y video hasta el plazo/cancelación; también admite `ultimo` en lugar del ID. La demo envía `continuous=true`. Las coincidencias se informan como `observation`, no como `found`, y el plazo termina con `completed/duration_elapsed`. `completed` no garantiza haber reconocido a la persona. La etiqueta solo aparece mientras los fotogramas confirman la identidad. Aún exige un solo rostro visible. Ver la guía A y el contrato para las transiciones y los errores de cámara.

## Próxima comprobación: demo común A→B

El usuario ya confirmó A y B por separado en Lyrical. Ahora seguir [Integracion_A_B_Desde_El_ZIP.md](Integracion_A_B_Desde_El_ZIP.md): compilar una vez el ejecutable nuevo `vision_ab_demo`, abrir un solo publicador de cámara, A y B, y usar un único orquestador de prueba. No arrancar `person_demo`, `search_demo` ni el detector continuo `yolo_node` en esa sesión. El flujo exige `registered` → `llegada` manual → `buscar` → resultado real B asociado a la persona. La demo no ejecuta movimiento, aproximación, agarre ni entrega. Las guías individuales siguen disponibles para diagnóstico.

## Localización del destinatario (v0.7)

El usuario confirmó A→B en Lyrical. Se amplió A, sin crear D: puede localizar al ID original entre varios rostros. En la demo común, después de `found`: `agarrado` y `regreso_sala` son confirmaciones manuales; `localizar_destinatario --timeout 90` activa A; `detenido` confirma parada a mano solo con una observación reconocida reciente. No se ejecuta movimiento, aproximación ni entrega. Ver Localizacion_Destinatario.md y la guía conjunta actualizada. Prueba física de la ampliación pendiente.
