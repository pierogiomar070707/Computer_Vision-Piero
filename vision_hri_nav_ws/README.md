# Instalar la integración de Milo · HRI, Visión y Navegación

Esta carpeta reúne HRI, Visión, el panel de cámara, los scripts de prueba y el perfil de giro. La instalación recupera la revisión de Milo que se usó en el PC de desarrollo, verifica los modelos por SHA-256 y prepara la imagen `milo:humble`. El recorrido se prueba en Gazebo con Nav2 y Garra simulada.

## 1. Preparar el PC

Usa Ubuntu de 64 bits con una sesión de escritorio, Internet y cámara USB para seguir la prueba con webcam. Docker Engine con Compose v2 debe estar instalado y accesible desde tu usuario. En el PC de desarrollo se usó Ubuntu 26.04 con ROS 2 Humble dentro de Docker. Comprueba los requisitos antes de clonar. [Instalación de Docker en Ubuntu](https://docs.docker.com/engine/install/ubuntu/)

```bash
sudo apt update
sudo apt install -y git curl python3 xauth x11-xserver-utils
docker info --format '{{.ServerVersion}}'
docker compose version
```

Si Docker devuelve un error de permisos, configura el acceso de tu usuario y vuelve a iniciar sesión. [Acceso a Docker sin sudo](https://docs.docker.com/engine/install/linux-postinstall/)

## 2. Clonar e instalar

```bash
cd "$HOME"
git clone https://github.com/pierogiomar070707/Computer_Vision-Piero.git
cd Computer_Vision-Piero/vision_hri_nav_ws
bash scripts/instalar_workspace_milo.sh
```

Espera `Workspace preparado en .../vision_hri_nav_ws`. El instalador crea `$HOME/vision_hri_nav_ws` como enlace a la carpeta clonada para que los comandos de la guía funcionen. Si ya tienes una carpeta en esa ruta, conserva tu copia con otro nombre antes de volver a ejecutar. Mantén el repositorio clonado en su ubicación o actualiza el enlace si lo mueves.

Se recupera Milo en `$HOME/robotics_lab/projects/robocup/milo_simulation/milo_ws`, fijado al commit `5da11d5bacb46239a00a28e6a47386bfe790adb5`. El instalador descarga YuNet, SFace y la voz Lessac desde revisiones fijadas y verifica sus hashes. El instalador copia `best.pt` desde la entrega A+B incluida en el mismo repositorio y verifica su hash. Para la prueba por voz, conecta también un micrófono y un parlante al PC. El primer arranque de voz construye la imagen adicional `milo:humble-voz` y descarga el modelo inglés de Vosk. Para probar por texto basta con la instalación común.

Si `milo:humble` falta, el instalador la construye con la receta de la revisión fijada. La primera compilación puede tardar. Si ya tienes esa imagen, comprueba sus dependencias y reutilízala. Las dependencias que Ubuntu y ROS sirven mediante APT pueden variar con el tiempo. La instalación recupera el código, la configuración y los pesos de esta entrega.

## 3. Elegir la prueba de la Entrega 3

En ambas pruebas, Nav2 mueve a Milo en Gazebo y la garra simulada envía las confirmaciones de agarre y entrega. En ninguna se recoge ni se entrega físicamente el objeto. Abre la guía elegida y empieza en su paso 0.

### Parte 1 · Interacción por texto

Un script envía por texto el nombre del invitado y su pedido para emular la conversación. La cámara real registra el rostro, detecta el objeto y reconoce al destinatario. [Abrir la guía](Prueba_Vision_HRI_Navegacion_Milo.md).

### Parte 2 · Interacción por voz

La persona responde por un micrófono real, escucha a Milo por un parlante real y muestra el rostro y el objeto a la cámara. Vosk transcribe las respuestas en inglés y Piper reproduce la voz de Milo. [Abrir la guía](Prueba_Voz_Vision_HRI_Milo.md).

Para la prueba base con Visión simulada, usa la [guía HRI + Navegación](Prueba_HRI_Navegacion_Milo.md). El [plan de integración](PLAN_INTEGRACION.md) conserva el registro del reto y las referencias de los equipos.

## Archivos locales de cada instalación

Los contenedores generan las compilaciones. Los reportes de ejecución quedan en `reportes/` y los registros faciales se generan durante la prueba en el contenedor de Visión. La instalación crea una sesión nueva para registrar a los participantes. Los hashes de los pesos faciales están en `src/vision/robocup_vision/config/face_models.json` y los de YOLO y Piper en el instalador.
