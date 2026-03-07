"""
SKILL DE ALEXA - REPRODUCTOR DE MÚSICA PERSONAL
Versión mejorada con: aleatorio, repetir, buscar por nombre
"""

import logging
import random
import requests
from flask import Flask, request, jsonify
from difflib import get_close_matches

app = Flask(__name__)
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# =============================================================
GOOGLE_API_KEY = "AIzaSyDtqMy-2_clbkAs7Rp-GrUr0XN-M2-lsSQ"
FOLDER_ID      = "1Ugm0yl2nhJ0R8_chmYitd62MOvqI0Lb1"
# =============================================================

estado = {
    "lista": [],
    "index": 0,
    "modo_aleatorio": False,
    "modo_repetir": False,
}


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
        canciones = []
        for f in archivos:
            nombre = f["name"]
            for ext in [".mp3", ".m4a", ".ogg", ".flac", ".wav"]:
                nombre = nombre.replace(ext, "")
            canciones.append({"id": f["id"], "titulo": nombre})
        logger.info(f"Encontradas {len(canciones)} canciones")
        return canciones
    except Exception as e:
        logger.error(f"Error Drive: {e}")
        return []


def get_url(song_id):
    return f"https://drive.google.com/uc?export=download&id={song_id}"


def preparar_playlist(aleatorio=None):
    lista = obtener_canciones_de_drive()
    if aleatorio is True or (aleatorio is None and estado["modo_aleatorio"]):
        random.shuffle(lista)
        estado["modo_aleatorio"] = True
    else:
        estado["modo_aleatorio"] = False
    estado["lista"] = lista
    estado["index"] = 0
    return lista


def buscar_cancion(nombre_buscado):
    """Busca una canción por nombre aproximado."""
    lista = estado["lista"]
    if not lista:
        lista = preparar_playlist()
    titulos = [c["titulo"].lower() for c in lista]
    coincidencias = get_close_matches(nombre_buscado.lower(), titulos, n=1, cutoff=0.4)
    if coincidencias:
        index = titulos.index(coincidencias[0])
        return index
    # Búsqueda parcial si no hay coincidencia exacta
    for i, titulo in enumerate(titulos):
        if nombre_buscado.lower() in titulo:
            return i
    return None


def respuesta_reproducir(index, behavior="REPLACE_ALL"):
    lista = estado["lista"]
    if not lista:
        lista = preparar_playlist()
    if not lista:
        return respuesta_vacia()
    index = index % len(lista)
    estado["index"] = index
    cancion = lista[index]
    url = get_url(cancion["id"])
    logger.info(f"▶ [{index+1}/{len(lista)}] {cancion['titulo']} | aleatorio={estado['modo_aleatorio']} repetir={estado['modo_repetir']}")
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


def respuesta_hablar(texto):
    return {
        "version": "1.0",
        "response": {
            "outputSpeech": {"type": "PlainText", "text": texto},
            "shouldEndSession": False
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
    slots        = body.get("request", {}).get("intent", {}).get("slots", {})

    logger.info(f"→ {request_type} | {intent_name}")

    # ── Abrir skill ─────────────────────────────────────────────
    if request_type == "LaunchRequest":
        preparar_playlist()
        return jsonify(respuesta_reproducir(0))

    # ── Intents ─────────────────────────────────────────────────
    if request_type == "IntentRequest":

        # Reproducir normal
        if intent_name == "PlayMusicIntent":
            preparar_playlist(aleatorio=False)
            return jsonify(respuesta_reproducir(0))

        # Modo aleatorio
        if intent_name == "PlayRandomIntent":
            preparar_playlist(aleatorio=True)
            return jsonify(respuesta_reproducir(0))

        # Repetir canción actual
        if intent_name == "RepeatSongIntent":
            estado["modo_repetir"] = True
            return jsonify(respuesta_reproducir(estado["index"]))

        # Desactivar repetir
        if intent_name == "StopRepeatIntent":
            estado["modo_repetir"] = False
            return jsonify(respuesta_hablar("Modo repetir desactivado."))

        # Buscar canción por nombre
        if intent_name == "PlaySongByNameIntent":
            nombre = slots.get("cancion", {}).get("value", "")
            if nombre:
                if not estado["lista"]:
                    preparar_playlist()
                index = buscar_cancion(nombre)
                if index is not None:
                    return jsonify(respuesta_reproducir(index))
                else:
                    return jsonify(respuesta_hablar(f"No encontré la canción {nombre}."))
            return jsonify(respuesta_hablar("No entendí el nombre de la canción."))

        # Siguiente
        if intent_name == "AMAZON.NextIntent":
            return jsonify(respuesta_reproducir(estado["index"] + 1))

        # Anterior
        if intent_name == "AMAZON.PreviousIntent":
            return jsonify(respuesta_reproducir(estado["index"] - 1))

        # Reanudar
        if intent_name == "AMAZON.ResumeIntent":
            return jsonify(respuesta_reproducir(estado["index"]))

        # Parar/Pausar
        if intent_name in ("AMAZON.PauseIntent", "AMAZON.StopIntent", "AMAZON.CancelIntent"):
            return jsonify(respuesta_parar())

    # ── Eventos AudioPlayer ──────────────────────────────────────
    if request_type == "AudioPlayer.PlaybackNearlyFinished":
        lista = estado["lista"]
        if lista:
            current = int(body["request"].get("token", "0"))
            # Si modo repetir, encola la misma canción
            if estado["modo_repetir"]:
                next_index = current
            else:
                next_index = (current + 1) % len(lista)
            cancion = lista[next_index]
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
        "AudioPlayer.PlaybackStarted", "AudioPlayer.PlaybackFinished",
        "AudioPlayer.PlaybackStopped", "AudioPlayer.PlaybackFailed",
        "SessionEndedRequest"
    ):
        token = body.get("request", {}).get("token")
        if token is not None:
            estado["index"] = int(token)
        return jsonify(respuesta_vacia())

    return jsonify(respuesta_vacia())


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=10000)
