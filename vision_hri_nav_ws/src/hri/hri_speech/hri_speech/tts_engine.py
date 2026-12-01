from functools import lru_cache
from io import BytesIO
from pathlib import Path
import os
import subprocess
import wave

import numpy as np
import sounddevice as sd


DEFAULT_MODEL = (
    Path(__file__).resolve().parents[2] / "models" / "piper" / "en_US-lessac-medium.onnx"
)


@lru_cache(maxsize=1)
def cargar_voz(modelo):
    from piper import PiperVoice

    return PiperVoice.load(str(modelo))


def hablar_con_piper(texto, modelo=DEFAULT_MODEL):
    ruta = Path(modelo).expanduser()
    if not ruta.is_file():
        raise FileNotFoundError(f"No se encontró el modelo Piper: {ruta}")
    voz = cargar_voz(ruta)
    with BytesIO() as buffer:
        with wave.open(buffer, "wb") as archivo_wav:
            voz.synthesize_wav(correct_pronun(texto), archivo_wav)
        buffer.seek(0)
        with wave.open(buffer, "rb") as archivo_wav:
            frecuencia = archivo_wav.getframerate()
            audio = archivo_wav.readframes(archivo_wav.getnframes())
    if os.environ.get("PULSE_SERVER"):
        salida = os.environ.get("PULSE_SINK") or "@DEFAULT_SINK@"
        subprocess.run(
            ["pacat", "--playback", "--raw", "--format=s16le", "--channels=1",
             f"--rate={frecuencia}", f"--device={salida}", "--volume=65536",
             "--stream-name=Milo Piper"],
            input=audio, check=True,
        )
        return
    sd.play(np.frombuffer(audio, dtype=np.int16), frecuencia)
    sd.wait()


dicc_pronun = {"cocacola": "coh cah colah",
"coca-cola": "coh cah colah",
"MILO": "may loh",
"Milo": "may loh",
"UNAB": "uhnab",
"chile": "shih leh",
"andes": "ahn des",
"robot": "roh boht",
"MARTA": "marh tah",
"martha": "marh tah",
"pepsi": "pet ci",
"fanta": "fan tah",
"alejandra": "ah leh hahn drah",
"nicolás": "nee coh lahs",
"nicolas": "nee coh lahs",
"diego": "dee eh goh",
"rubik": "roo bick",
"redbull": "red bull",
"tv_stand": "tee vee stand",
"tv": "tee vee",
"bedside_table": "bedside table",
"coat_rack": "coat rack",
"coffee_table": "coffee table",
"cooking_table": "cooking table",
"dining_table": "dining table",
"dinner_table": "dinner table",
"kitchen_trash_bin": "kitchen trash bin",
"laundry_table": "laundry table",
"laundry_trash_bin": "laundry trash bin",
"living_room": "living room",
"washing_machine": "washing machine"
}

def correct_pronun(text):
    for palabra, pronunciacion in dicc_pronun.items():
        text = text.replace(palabra, pronunciacion)
    return text


def main():
    hablar_con_piper("Hello, I am Milo.")


if __name__ == "__main__":
    main()
