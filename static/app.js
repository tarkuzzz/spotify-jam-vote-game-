const $ = (id) => document.getElementById(id);
const ECRANS = ["accueil", "attente", "proposition", "vote", "resultat", "fin"];

// { code, prenom } : survit au rechargement de la page, propre à chaque onglet.
let session = JSON.parse(sessionStorage.getItem("session"));
let socket = null;

function afficherErreur(texte) {
  $("message").textContent = texte;
  $("message").hidden = !texte;
}

function montrerEcran(nom) {
  for (const ecran of ECRANS) $(ecran).hidden = ecran !== nom;
}

function remplirListe(id, textes) {
  $(id).replaceChildren(...textes.map((texte) => {
    const li = document.createElement("li");
    li.textContent = texte;
    return li;
  }));
}

// --- Routes (étape 2) ---

async function poster(chemin, prenom) {
  let reponse;
  try {
    reponse = await fetch(chemin, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ prenom }),
    });
  } catch {
    throw new Error("Le serveur ne répond pas.");
  }
  const donnees = await reponse.json().catch(() => ({}));
  if (!reponse.ok) {
    const texte = typeof donnees.detail === "string" ? donnees.detail : "inconnue";
    const erreur = new Error(`Erreur ${reponse.status} : ${texte}`);
    erreur.status = reponse.status;
    throw erreur;
  }
  return donnees;
}

const rejoindre = (code, prenom) =>
  poster(`/parties/${encodeURIComponent(code)}/joueurs`, prenom);

function entrer(code, prenom) {
  session = { code, prenom };
  sessionStorage.setItem("session", JSON.stringify(session));
  afficherErreur("");
  $("code-affiche").textContent = code;
  montrerEcran("attente");
  connecter();
}

function quitter() {
  sessionStorage.removeItem("session");
  location.reload();
}

$("creer").onclick = async () => {
  const prenom = $("prenom").value;
  try {
    const { code } = await poster("/parties", prenom);
    entrer(code, prenom.trim().replace(/\s+/g, " "));
  } catch (erreur) { afficherErreur(erreur.message); }
};

$("form-rejoindre").onsubmit = async (evenement) => {
  evenement.preventDefault();
  const code = $("code").value.trim().toUpperCase();
  if (!code) return afficherErreur("Entre le code de la partie.");
  try {
    const { prenom } = await rejoindre(code, $("prenom").value);
    entrer(code, prenom);
  } catch (erreur) { afficherErreur(erreur.message); }
};

// --- Temps réel (étape 3) ---

function connecter() {
  $("reconnexion").hidden = false;
  const protocole = location.protocol === "https:" ? "wss" : "ws";
  const { code, prenom } = session;
  socket = new WebSocket(
    `${protocole}://${location.host}/ws/${code}?prenom=${encodeURIComponent(prenom)}`);
  socket.onmessage = (evenement) => {
    const donnees = JSON.parse(evenement.data);
    if (donnees.erreur) return afficherErreur(donnees.erreur);
    $("reconnexion").hidden = true;
    afficherErreur("");
    afficherPartie(donnees);
  };
  socket.onclose = () => {
    $("reconnexion").hidden = false;
    setTimeout(revenir, 2000);
  };
}

// Après une coupure : reprendre sa place, puis rouvrir le WebSocket.
async function revenir() {
  try {
    await rejoindre(session.code, session.prenom);
    connecter();
  } catch (erreur) {
    if (erreur.status === 404) return quitter();
    setTimeout(revenir, 2000); // le serveur n'a pas encore vu la coupure
  }
}

function envoyer(action, donnees = {}) {
  if (!socket || socket.readyState !== WebSocket.OPEN) {
    return afficherErreur("Pas connecté au groupe pour l'instant.");
  }
  socket.send(JSON.stringify({ action, ...donnees }));
}

$("form-lancer").onsubmit = (evenement) => {
  evenement.preventDefault();
  envoyer("lancer", { nb_tours: Number($("nb-tours").value) });
};
$("form-proposer").onsubmit = (evenement) => {
  evenement.preventDefault();
  envoyer("proposer", { titre: $("titre").value });
};
$("oui").onclick = () => envoyer("voter", { oui: true });
$("non").onclick = () => envoyer("voter", { oui: false });
$("suivant").onclick = () => envoyer("suivant");
$("passer").onclick = () => {
  if (confirm("Passer ce tour ? La chanson en cours sera abandonnée.")) envoyer("passer_tour");
};
$("nouvelle").onclick = quitter;

function afficherPartie(partie) {
  const moi = session.prenom;
  const hote = partie.hote === moi;
  const { etat, chanson } = partie;
  montrerEcran(etat);

  $("groupe").hidden = etat === "fin";
  remplirListe("joueurs", partie.joueurs.map((j) =>
    j.prenom + (j.prenom === moi ? " (toi)" : "") + (j.connecte ? "" : " · déconnecté")));
  $("passer").hidden = !(hote && (etat === "proposition" || etat === "vote"));

  if (etat === "attente") {
    $("form-lancer").hidden = !hote;
    $("attente-hote").hidden = hote;
  } else if (etat === "proposition") {
    const monTour = partie.joueur_actuel === moi;
    $("titre-tour").textContent = monTour
      ? "À toi de proposer" : `${partie.joueur_actuel} choisit une chanson`;
    $("form-proposer").hidden = !monTour;
  } else if (etat === "vote") {
    $("titre").value = "";
    const peutVoter = chanson.proposeur !== moi && !chanson.ont_vote.includes(moi);
    $("vote-proposeur").textContent = `${chanson.proposeur} propose`;
    $("vote-titre").textContent = chanson.titre;
    $("boutons-vote").hidden = !peutVoter;
    const restants = partie.joueurs.filter((j) =>
      j.connecte && j.prenom !== chanson.proposeur && !chanson.ont_vote.includes(j.prenom));
    $("vote-attente").textContent = peutVoter
      ? "" : `On attend : ${restants.map((j) => j.prenom).join(", ") || "le retour d'un joueur"}`;
  } else if (etat === "resultat") {
    $("resultat-titre").textContent = chanson.titre;
    $("resultat-texte").textContent = chanson.gardee ? "Gardée" : "Pas gardée";
    remplirListe("resultat-votes", Object.entries(chanson.votes).map(
      ([prenom, oui]) => `${prenom} : ${oui ? "oui" : "non"}`));
  } else if (etat === "fin") {
    remplirListe("gardees", partie.gardees);
    $("aucune").hidden = partie.gardees.length > 0;
  }
}

if (session) {
  $("code-affiche").textContent = session.code;
  montrerEcran("attente");
  $("reconnexion").hidden = false;
  revenir();
}
