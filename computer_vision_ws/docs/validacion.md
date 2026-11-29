# Validación de la entrega
Fecha, 29 de noviembre de 2026.

| Comprobación | Resultado y evidencia |
|---|---|
| Lyrical · compilación | colcon build terminó correctamente en el PC de desarrollo |
| Pruebas automáticas | 57 tests correctos, con estados, imágenes y motores sintéticos |
| Arranque de ejecutables | A, B y puente HRI arrancaron mediante ros2 run |
| Modelos reales | A/B procesaron una imagen negra de 640 × 480 y publicaron imágenes anotadas |
| Prueba física local | Piero confirmó que la carpeta local funciona correctamente, después de comprobar la visualización de localizar_destinatario |
| Humble | Instalación y comandos preparados. Validación de esta entrega pendiente |
| Integración robot | Pendientes ensayos de HRI, Navegación, Garra y comunicación entre equipos |

La confirmación física es un reporte del usuario. Las pruebas automáticas anteriores se ejecutaron en una sesión con sockets UDP restringidos y cámara sin acceso desde el agente. La comunicación de esas pruebas ROS se verificó en un mismo proceso.

## Ejecutar las pruebas existentes
Desde el workspace, con la distribución instalada activada:

```bash
source scripts/entorno_vision.bash
ROS_DOMAIN_ID=89 ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST python -m unittest discover -s src/robocup_vision/test -v
```

Para repetirlas en Humble puede usarse ROS_LOCALHOST_ONLY=1 en lugar de ROS_AUTOMATIC_DISCOVERY_RANGE. Utiliza un dominio separado de una misión en curso.

Al validar otro equipo registra Ubuntu, arquitectura, ROS, Python, cámara, versiones de dependencias, parámetros, SHA de modelos y casos que pasaron o fallaron. El archivo ESTADO_VALIDACION.md conserva el historial anterior.
