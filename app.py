"""
SKILL DE ALEXA - REPRODUCTOR DE MÚSICA PERSONAL
Lee automáticamente todos los MP3 de tu carpeta de Google Drive
"""

import logging
import random
import requests
from flask import Flask, request, jsonify

app = Flask(__name__)
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# =============================================================
GOOGLE_API_KEY = "AIzaSyDtqMy-2_clbkAs7Rp-GrUr0XN-M2-lsSQ"
FOLDER_ID      = "1Ugm0yl2nhJ0R8_chmYitd62MOvqI0Lb1"
ALEATORIO      = True
# =============================================================

playlist_estado = {"lista": [], "index": 0}


def obtener_canciones_de_drive():
    url = "https://www.googleapis.com/drive/v3/files"
    params = {
        "q": f"'{FOLDER_ID}' in parents and mimeType contains 'audio'",
        "key": GOOGLE_API_KEY,
        "fields": "files(id,name)",
        "pageSize": 500
    }
    try:
        resp = requests.get(url, params=params, timeout=10)
        datos = resp.json()
        archivos = datos.get("files", [])
        logger.info(f"Encontradas {len(archivos)} canciones en Drive")
        canciones = []
        for f in archivos:
            nombre = f["name"].replace(".mp3","").replace(".m4a","").replace(".ogg","")
            canciones.append({"id": f["id"], "titulo": nombre})
        return canciones
    except Exception as e:
        logger.error(f"Error obteniendo canciones: {e}")
        return []


def get_url(song_id):
    return f"https://drive.google.com/uc?export=download&id={song_id}"


def preparar_playlist():
    lista = obtener_canciones_de_drive()
    if ALEATORIO:
        random.shuffle(lista)
    playlist_estado["lista"] = lista
    playlist_estado["index"] = 0
    return lista


def respuesta_reproducir(index, behavior="REPLACE_ALL"):
    lista = playlist_estado["lista"]
    if not lista:
        lista = preparar_playlist()
    if not lista:
        return respuesta_vacia()
    index = index % len(lista)
    playlist_estado["index"] = index
    cancion = lista[index]
    url = get_url(cancion["id"])
    logger.info(f"▶ [{index+1}/{len(lista)}] {cancion['titulo']}")
    return {
        "version": "1.0",
        "response": {
            "directives": [{
                "type": "AudioPlayer.Play",
                "playBehavior": behavior,
                "audioItem": {
                    "stream": {
                        "token": str(index),
                        "url": url,
                        "offsetInMilliseconds": 0
                    }
                }
            }],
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


@app.route("/", methods=["GET"])
def home():
    canciones = obtener_canciones_de_drive()
    return jsonify({
        "status": "ok",
        "canciones_encontradas": len(canciones),
        "canciones": [c["titulo"] for c in canciones]
    })


@app.route("/", methods=["POST"])
def skill():
    body = request.get_json()
    request_type = body.get("request", {}).get("type", "")
    intent_name  = body.get("request", {}).get("intent", {}).get("name", "")
    logger.info(f"→ {request_type} | {intent_name}")

    if request_type == "LaunchRequest":
        preparar_playlist()
        return jsonify(respuesta_reproducir(0))

    if request_type == "IntentRequest":
        if intent_name == "AMAZON.ResumeIntent":
            return jsonify(respuesta_reproducir(playlist_estado["index"]))
        if intent_name == "AMAZON.NextIntent":
            return jsonify(respuesta_reproducir(playlist_estado["index"] + 1))
        if intent_name == "AMAZON.PreviousIntent":
            return jsonify(respuesta_reproducir(playlist_estado["index"] - 1))
        if intent_name in ("AMAZON.PauseIntent","AMAZON.StopIntent","AMAZON.CancelIntent"):
            return jsonify(respuesta_parar())

    if request_type == "AudioPlayer.PlaybackNearlyFinished":
        lista = playlist_estado["lista"]
        if lista:
            current    = int(body["request"].get("token", "0"))
            next_index = (current + 1) % len(lista)
            cancion    = lista[next_index]
            return jsonify({
                "version": "1.0",
                "response": {
                    "directives": [{
                        "type": "AudioPlayer.Play",
                        "playBehavior": "ENQUEUE",
                        "audioItem": {
                            "stream": {
                                "token": str(next_index),
                                "url": get_url(cancion["id"]),
                                "offsetInMilliseconds": 0,
                                "expectedPreviousToken": str(current)
                            }
                        }
                    }]
                }
            })

    if request_type in (
        "AudioPlayer.PlaybackStarted","AudioPlayer.PlaybackFinished",
        "AudioPlayer.PlaybackStopped","AudioPlayer.PlaybackFailed",
        "SessionEndedRequest"
    ):
        token = body.get("request", {}).get("token")
        if token is not None:
            playlist_estado["index"] = int(token)
        return jsonify(respuesta_vacia())

    return jsonify(respuesta_vacia())


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=10000)
