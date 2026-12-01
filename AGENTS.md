# Instrucciones para trabajar en este repositorio
Para la Entrega 3 integrada de Milo, lee vision_hri_nav_ws/README.md. Clona el repositorio completo y usa su instalador. Elige la Parte 1 para pedidos emulados por texto y la Parte 2 para micrófono y parlante reales. Ambas usan cámara real, navegación en Gazebo y garra simulada.

La Entrega 2 de visión A+B está en computer_vision_ws/. Lee su README, docs/validacion.md y docs/integracion_equipos.md antes de proponer cambios.

- Lyrical tiene compilación y pruebas locales documentadas. Humble incluye adaptación de dependencias y comandos, con validación de esta entrega pendiente.
- Usa el mismo código de src/robocup_vision en ambas distribuciones. Documenta las diferencias de instalación en las guías correspondientes.
- Trabaja desde computer_vision_ws/ al ejecutar colcon. Conserva los contratos ROS y la correlación request_id.
- Para la demo conjunta ejecuta una cámara, A, B y vision_ab_demo. Para HRI usa su orquestador y hri_vision_bridge.
- La demo confirma llegada, agarre, regreso, parada y entrega de forma manual. Registra ese alcance en los resultados.
- Los registros faciales se crean localmente en data_dir. Excluye datos de participantes, .venv_ros, build, install, log, caches y resultados de entrenamiento de los commits.
- Los modelos faciales se descargan con scripts/descargar_modelos_a.py y se verifican contra config/face_models.json. Conserva las licencias de terceros.
- best.pt es el peso de objetos de esta entrega. Su SHA-256 está en docs/modelos.md.
- Antes de probar, identifica Ubuntu, arquitectura, Python, distribución ROS, cámara y requisitos del equipo. En Jetson comprueba la compatibilidad de PyTorch con JetPack.
- Para cambios del flujo ejecuta las pruebas existentes de src/robocup_vision/test. Mantén diferenciadas las pruebas sintéticas, las confirmaciones físicas del usuario y los ensayos en el robot.
- Los prototipos de Dataset/, ID_detection/ y Pose_Estimate/ tienen sus propias guías. Las interfaces implementadas de esta entrega se describen en computer_vision_ws/docs/integracion_equipos.md.
