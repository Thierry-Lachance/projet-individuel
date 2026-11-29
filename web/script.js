const element_video = document.getElementById("video");
const canevas = document.getElementById("canevas");
const statut = document.getElementById("statut");
let flux_video;
let minuterie_envoi;

// Envoie l'image de la caméra au serveur
async function envoyerImage() {
  if (!flux_video) return; // si on n'a pas de video on skip
  if (element_video.readyState < 2) { // si la video n'est pas prête on attend
    minuterie_envoi = setTimeout(envoyerImage, 200); // on réessaie dans 200ms
    return;
  }

  // On copie l'image de la vidéo dans le canevas
  canevas.width = element_video.videoWidth;
  canevas.height = element_video.videoHeight;
  canevas.getContext("2d").drawImage(element_video, 0, 0);
  const image_binaire = await new Promise((resoudre) =>
    canevas.toBlob(resoudre, "image/jpeg", 0.8)
  );
  // Si l'image n'est pas prête, on réessaie dans 200ms
  if (!image_binaire) {
    minuterie_envoi = setTimeout(envoyerImage, 200);
    return;
  }

  // On envoie l'image au serveur
  try {
    const reponse = await fetch("/api/frame", { // utilisation de frame de l'API retourne un JSON
      method: "POST",
      body: image_binaire,
      headers: { "Content-Type": "image/jpeg" }, // type de image JPEG
    });
    if (!reponse.ok) { //verifier si tout est ok a partir du JSON
      throw new Error("Le serveur n'a pas accepté l'image.");
    }

    const resultat = await reponse.json(); // on récupère le JSON du serveur
    if (resultat.qr_valide) { //si le QR est bon on stop
      arreter_flux_camera();
      statut.textContent = "Code QR détecté : " + resultat.donnees_qr; // affiche le resultat du QR
      return;
    }
  } catch (erreur) {
    arreter_flux_camera();
    statut.textContent = "Erreur d'envoi de l'image : " + erreur.message;
    return;
  }

  minuterie_envoi = setTimeout(envoyerImage, 200); // on réessaie dans 200ms
}

// Arrête la cam
function arreter_flux_camera() {
  clearTimeout(minuterie_envoi);
  if (flux_video) {
    flux_video.getTracks().forEach((piste) => piste.stop());
  }
  flux_video = null;
  element_video.srcObject = null;
}

// Démarre la détection 
async function demarrer_detection() {
  if (flux_video) return;

  if (!window.isSecureContext || !navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) { // Vérifie si le secure et la cam est dispo
    statut.textContent = "L'accès à la caméra nécessite HTTPS ou localhost.";
    return;
  }

  try {
    // Demande l'accès à la cam
    flux_video = await navigator.mediaDevices.getUserMedia({
      video: { facingMode: { ideal: "environment" } },
      audio: false,
    });
    element_video.srcObject = flux_video;
    statut.textContent = "Recherche d'un code QR...";
    envoyerImage();
  } catch (erreur) {
    arreter_flux_camera();
    statut.textContent = "Camera access failed: " + erreur.message;
  }
}

document.getElementById("demarrer").onclick = demarrer_detection; // Démarre la détection de QR code
window.addEventListener("pagehide", arreter_flux_camera); // Arrête la caméra si on quitte la page