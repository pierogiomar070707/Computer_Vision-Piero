FROM milo:humble
USER root
RUN apt-get update && apt-get install -y --no-install-recommends \
    libportaudio2 libasound2-plugins pulseaudio-utils \
    && rm -rf /var/lib/apt/lists/*
RUN python3 -m pip install --no-cache-dir vosk==0.3.45 sounddevice==0.5.2 piper-tts==1.3.0
COPY src/hri/docker/asound.conf /etc/asound.conf
USER ros
