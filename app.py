"""
=============================================================
  SKILL DE ALEXA - REPRODUCTOR DE MÚSICA PERSONAL
  Para correr en Render.com
=============================================================
"""

import json
import logging
import random
from flask import Flask, request, jsonify

app = Flask(__name__)
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# =============================================================
#  ↓↓↓  AGREGA AQUÍ LOS IDs DE TUS ARCHIVOS DE GOOGLE DRIVE  ↓↓↓
# =============================================================
# Cómo obtener el ID:
#   1. Sube tu MP3 a Google Drive
#   2. Clic derecho → Compartir → "Cualquier persona con el enlace"
#   3. El enlace es: https://drive.google.com/file/d/ ID_AQUI /view
#   4. Copia solo la parte del ID (la cadena larga)

CANCIONES = [
    {"id": "PEGA_AQUI_ID_CANCION_1", "titulo": "Canción 1", "artista": "Artista 1"},
    {"id": "PEGA_AQUI_ID_CANCION_2", "titulo": "Canción 2", "artista": "Artista 2"},
    {"id": "PEGA_AQUI_ID_CANCION_3", "titulo": "Canción 3", "artista": "Artista 3"},
    # Agrega todas las que quieras con el mismo formato ↑
]

ALEATORIO = True  # True = mezcla canciones, False = en orden

# =============================================================
#  NO TOQUES NADA DE AQUÍ PARA ABAJO
# =============================================================

playlist_estado = {"lista": [], "index": 0}

def get_url(song_id):
    return f"https://drive.google.com/uc?export=download&id={song_id}"

def preparar_playlist():
    lista = CANCIONES.copy()
    if ALEATORIO:
        random.shuffle(lista)
    playlist_estado["lista"] = lista
    playlist_estado["index"] = 0
    return lista

def respuesta_reproducir(index, behavior="REPLACE_ALL"):
    lista = playlist_estado["lista"]
    if not lista:
        lista = preparar_playlist()

    index = index % len(lista)
    playlist_estado["index"] = index
    cancion = lista[index]
    url = get_url(cancion["id"])

    logger.info(f"▶ Reproduciendo [{index}]: {cancion['titulo']} - {cancion['artista']}")

    return {
        "version": "1.0",
        "response": {
            "directives": [
                {
                    "type": "AudioPlayer.Play",
                    "playBehavior": behavior,
                    "audioItem": {
                        "stream": {
                            "token": str(index),
                            "url": url,
                            "offsetInMilliseconds": 0
                        }
                    }
                }
            ],
            "shouldEndSession": True
        }
    }

def respuesta_parar():
    return {
        "version": "1.0",
        "response": {
            "directives": [{"type": "AudioPlayer.Stop"}],
            "shouldEndSession": True
        }
    }

def respuesta_vacia():
    return {"version": "1.0", "response": {}}


@app.route("/", methods=["POST"])
def skill():
    body = request.get_json()
    request_type = body.get("request", {}).get("type", "")
    intent_name = body.get("request", {}).get("intent", {}).get("name", "")

    logger.info(f"Request: {request_type} | Intent: {intent_name}")

    # ── Abrir la skill ──────────────────────────────────────────
    if request_type == "LaunchRequest":
        preparar_playlist()
        return jsonify(respuesta_reproducir(0))

    # ── Intents de control ──────────────────────────────────────
    if request_type == "IntentRequest":

        if intent_name == "AMAZON.ResumeIntent":
            return jsonify(respuesta_reproducir(playlist_estado["index"]))

        if intent_name == "AMAZON.NextIntent":
            nuevo_index = playlist_estado["index"] + 1
            return jsonify(respuesta_reproducir(nuevo_index))

        if intent_name == "AMAZON.PreviousIntent":
            nuevo_index = playlist_estado["index"] - 1
            return jsonify(respuesta_reproducir(nuevo_index))

        if intent_name in ("AMAZON.PauseIntent", "AMAZON.StopIntent", "AMAZON.CancelIntent"):
            return jsonify(respuesta_parar())

    # ── Eventos del AudioPlayer ─────────────────────────────────
    if request_type == "AudioPlayer.PlaybackNearlyFinished":
        # Encola la siguiente canción automáticamente
        lista = playlist_estado["lista"]
        if lista:
            current = int(body["request"].get("token", "0"))
            next_index = (current + 1) % len(lista)
            cancion = lista[next_index]
            url = get_url(cancion["id"])
            return jsonify({
                "version": "1.0",
                "response": {
                    "directives": [
                        {
                            "type": "AudioPlayer.Play",
                            "playBehavior": "ENQUEUE",
                            "audioItem": {
                                "stream": {
                                    "token": str(next_index),
                                    "url": url,
                                    "offsetInMilliseconds": 0,
                                    "expectedPreviousToken": str(current)
                                }
                            }
                        }
                    ]
                }
            })

    if request_type in (
        "AudioPlayer.PlaybackStarted",
        "AudioPlayer.PlaybackFinished",
        "AudioPlayer.PlaybackStopped",
        "AudioPlayer.PlaybackFailed",
        "SessionEndedRequest"
    ):
        token = body.get("request", {}).get("token")
        if token is not None:
            playlist_estado["index"] = int(token)
        return jsonify(respuesta_vacia())

    return jsonify(respuesta_vacia())


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=10000)
