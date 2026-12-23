from collections import defaultdict

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from jeu import ErreurJeu, Partie, nouveau_code

app = FastAPI()
app.mount("/static", StaticFiles(directory="static"), name="static")

parties = {}  # code -> Partie
connexions = defaultdict(dict)  # code -> {prenom: WebSocket}, dictionnaire vide au départ


class Demande(BaseModel):
    """Le JSON envoyé par le téléphone, ex. {"prenom": "Ana"}."""
    prenom: str


@app.exception_handler(ErreurJeu)
def repondre_erreur(requete, erreur):
    """Transforme toute ErreurJeu en réponse 400 : pas besoin de try dans les routes."""
    return JSONResponse({"detail": str(erreur)}, status_code=400)


@app.get("/")
def accueil():
    return FileResponse("static/index.html")


@app.post("/parties")
def creer_partie(demande: Demande):
    code_partie_actuelle = nouveau_code(parties)
    partie_en_cours = Partie(code_partie_actuelle, demande.prenom)
    parties[code_partie_actuelle] = partie_en_cours
    return {"code": code_partie_actuelle}


@app.post("/parties/{code}/joueurs")
def rejoindre_partie(code: str, demande: Demande):
    if code not in parties:
        raise HTTPException(404, "Code inconnu.")
    partie_vise = parties[code]
    joueur = partie_vise.rejoindre(demande.prenom)
    return {"prenom": joueur.prenom}


async def diffuser(code: str):
    """Envoie l'état de la partie à tous les téléphones connectés."""
    # À TOI, A : pour chaque websocket dans list(connexions[code].values()),
    #            envoie parties[code].vers_dict() avec send_json
    

@app.websocket("/ws/{code}")
async def temps_reel(websocket: WebSocket, code: str, prenom: str):
    # À TOI, B : accepte la connexion
    # À TOI, C : range websocket dans connexions[code], avec prenom comme clé
    # À TOI, D : appelle diffuser
    try:
        while True:
            message = await websocket.receive_json()  # les votes, plus tard
    except WebSocketDisconnect:
        del connexions[code][prenom]
        parties[code].deconnecter(prenom)
        await diffuser(code)
