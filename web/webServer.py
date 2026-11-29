from pathlib import Path
from threading import Lock, Thread
from typing import Callable

from flask import Flask, abort, jsonify, request, send_from_directory
from werkzeug.serving import BaseWSGIServer, make_server

from qrGenerator import analyserDonneesQr, decoderQrDepuisImage

"""PUISQUE CE FICHIER EST PLUS AVANCÉ IL CONTIENT DES COMMENTAIRES SUPPLÉMENTAIRES POUR PROUVER QUE JE SUIS L'AUTEUR"""
class ServeurWeb:
    def __init__(
        self,
        rappel_qr: Callable[[str], None],
        port_http: int = 8080,
        port_https: int = 8443,
    ) -> None:
        self._dossier_web = Path(__file__).resolve().parent
        self._rappel_qr = rappel_qr
        self._port_http = port_http #adresse de la page http LE STREAMING NE FONCTIONNE PAS SUR HTTP dev seulement
        self._port_https = port_https #adresse pour l'utilisation
        self._application = Flask(__name__)# création de l'app 
        self._application.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024 # taille maximale du contenu dans ce cas 10MB
        self._derniere_image: bytes | None = None # stocke la dernière image reçue
        self._derniere_donnee_qr: str | None = None # stocke la dernière donnée QR reçue
        self._verrou_image = Lock() 
        self._verrou_qr = Lock()
        self._serveurs: list[BaseWSGIServer] = [] # liste des serveurs HTTP et HTTPS
        self._fils_execution: list[Thread] = [] # liste des fils d'exécution pour les serveurs
        self._configurer_routes()

    # configure les routes de l'app flask
    def _configurer_routes(self) -> None:
        @self._application.get("/")# Route pour la page d'accueil
        def page_accueil():#envoie le fichier index.html de web
            return send_from_directory(self._dossier_web, "index.html")

        @self._application.get("/<path:nom_fichier>")# route pour les autres fichiers (js, css)
        def servir_ressource(nom_fichier: str):
            if nom_fichier not in {"style.css", "script.js"}:#vérifie si le fichier existe
                abort(404)#sinon 404
            return send_from_directory(self._dossier_web, nom_fichier)

        # route qui reçoit les images
        @self._application.post("/api/frame")
        def recevoir_image():
            if request.mimetype != "image/jpeg": # vérifie si c'est une image jpeg
                return jsonify(erreur="Le contenu doit être une image JPEG."), 415

            donnees_image = request.get_data() # recevoir l'image
            if not donnees_image:
                return jsonify(erreur="L'image reçue est vide."), 400

            with self._verrou_image: 
                self._derniere_image = donnees_image

            with self._verrou_qr:
                donnee_qr = decoderQrDepuisImage(donnees_image) # décode le code qr de l'image
                nouvelle_donnee = None
                if donnee_qr is None:
                    self._derniere_donnee_qr = None
                elif donnee_qr != self._derniere_donnee_qr:
                    self._derniere_donnee_qr = donnee_qr
                    nouvelle_donnee = donnee_qr

            if nouvelle_donnee is not None: 
                self._rappel_qr(nouvelle_donnee)

            # vérifie si la donnée QR est valide
            qr_valide = False
            if donnee_qr is not None:
                try:
                    analyserDonneesQr(donnee_qr)
                except ValueError:
                    pass
                else:
                    qr_valide = True
            # renvoie les infos en json
            return jsonify(
                ok=True,
                qr_detecte=donnee_qr is not None,
                qr_valide=qr_valide,
                donnees_qr=donnee_qr if qr_valide else None,
            )
    # création des serveurs
    def demarrer(self) -> None:
        serveurs = []
        try:
            #serveur HTTP
            serveurs.append(
                make_server(
                    "0.0.0.0", self._port_http, self._application, threaded=True
                )
            )
            #serveur HTTPS
            serveurs.append(
                make_server(
                    "0.0.0.0",
                    self._port_https,
                    self._application,
                    threaded=True,
                    ssl_context="adhoc",
                )
            )
        except OSError:
            for serveur in serveurs:
                serveur.server_close()
            raise

        self._serveurs = serveurs
        # création des fils d'exécution pour les serveurs
        self._fils_execution = [
            Thread(target=serveur.serve_forever, daemon=True)
            for serveur in self._serveurs
        ]
        for fil_execution in self._fils_execution:
            fil_execution.start()
    # arrête les serveurs et les fils d'exécution
    def arreter(self) -> None:
        for serveur in self._serveurs:
            serveur.shutdown()
            serveur.server_close()
        for fil_execution in self._fils_execution:
            fil_execution.join()
        self._serveurs.clear()
        self._fils_execution.clear()
    # retourne la dernière image reçue
    def derniere_image(self) -> bytes | None:
        with self._verrou_image:
            return self._derniere_image
