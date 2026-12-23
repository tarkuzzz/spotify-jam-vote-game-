"""Logique du jeu, sans aucun code web."""
import random
import string


class ErreurJeu(Exception):
    """Action interdite par les règles. Le message peut être montré au joueur."""


def nettoyer(texte):
    """Enlève les espaces en trop et refuse un texte vide."""
    texte = " ".join(texte.split())
    if not texte:
        raise ErreurJeu("Le texte est vide.")
    return texte


def nouveau_code(codes_utilises):
    """Retourne un code de 4 lettres qui n'est pas dans codes_utilises."""
    while True:
        code = "".join(random.choices(string.ascii_uppercase, k=4))
        if code not in codes_utilises:
            return code


class Joueur:
    """Une personne dans la partie."""

    def __init__(self, prenom):
        self.prenom = prenom
        self.connecte = True  # False après une coupure


class Chanson:
    """Une chanson proposée et ses votes."""

    def __init__(self, titre, proposeur):
        self.titre = titre
        self.proposeur = proposeur  # un Joueur
        self.votes = {}  # prénom -> True (oui) ou False (non)

    @property
    def gardee(self):
        """True s'il y a strictement plus de oui que de non."""
        oui = sum(self.votes.values())
        return oui > len(self.votes) - oui


class Partie:
    """etat : "attente" -> "proposition" -> "vote" -> "resultat" -> ... -> "fin" """

    def __init__(self, code, prenom_hote):
        self.code = code  # 4 lettres
        self.hote = Joueur(nettoyer(prenom_hote))
        self.joueurs = [self.hote]  # liste de Joueur, dans l'ordre des tours
        self.etat = "attente"  # attente, proposition, vote, resultat ou fin
        self.nb_tours = 0  # choisi par l'hôte
        self.tours_joues = 0  # un tour complet = chaque joueur a joué une fois
        self.chanson = None  # la chanson en cours de vote ou de résultat
        self.chansons = []  # toutes les chansons dont le vote est terminé

    @property
    def joueur_actuel(self):
        """Le joueur dont c'est le tour, ou None avant le début et après la fin."""
        if self.etat in ("attente", "fin"):
            return None
        return self.joueurs[self.tours_joues % len(self.joueurs)]

    @property
    def chansons_gardees(self):
        """Liste des Chanson gardées."""
        return [c for c in self.chansons if c.gardee]

    def rejoindre(self, prenom):
        """Ajoute un joueur, ou reconnecte celui qui revient avec le même prénom."""
        prenom = nettoyer(prenom)
        for joueur in self.joueurs:
            if joueur.prenom.casefold() == prenom.casefold():
                if joueur.connecte:
                    raise ErreurJeu("Ce prénom est déjà pris.")
                joueur.connecte = True
                return joueur
        if self.etat != "attente":
            raise ErreurJeu("La partie est déjà commencée.")
        joueur = Joueur(prenom)
        self.joueurs.append(joueur)
        return joueur

    def deconnecter(self, prenom):
        """Marque le joueur absent. Peut terminer le vote."""
        self._trouver(prenom).connecte = False
        self._terminer_vote_si_complet()

    def lancer(self, prenom, nb_tours):
        """Réservé à l'hôte. Commence la partie."""
        self._verifier_hote(prenom)
        self._verifier_etat("attente")
        if len(self.joueurs) < 2:
            raise ErreurJeu("Il faut au moins 2 joueurs.")
        if nb_tours < 1:
            raise ErreurJeu("Il faut au moins 1 tour.")
        self.nb_tours = nb_tours
        self.etat = "proposition"

    def proposer(self, prenom, titre):
        """Propose une chanson et ouvre le vote."""
        self._verifier_etat("proposition")
        if self._trouver(prenom) is not self.joueur_actuel:
            raise ErreurJeu("Ce n'est pas ton tour.")
        titre = nettoyer(titre)
        if any(c.titre.casefold() == titre.casefold() for c in self.chansons):
            raise ErreurJeu("Cette chanson a déjà été proposée.")
        self.chanson = Chanson(titre, self.joueur_actuel)
        self.etat = "vote"

    def voter(self, prenom, oui):
        """oui vaut True ou False. Le vote se termine seul quand tous ont voté."""
        self._verifier_etat("vote")
        joueur = self._trouver(prenom)
        if joueur is self.chanson.proposeur:
            raise ErreurJeu("Tu ne peux pas voter pour ta chanson.")
        if joueur.prenom in self.chanson.votes:
            raise ErreurJeu("Tu as déjà voté.")
        self.chanson.votes[joueur.prenom] = oui
        self._terminer_vote_si_complet()

    def suivant(self):
        """Quitte l'écran du résultat et passe au joueur suivant."""
        self._verifier_etat("resultat")
        self._avancer()

    def passer_tour(self, prenom):
        """Réservé à l'hôte. Pendant un vote, la chanson en cours est abandonnée."""
        self._verifier_hote(prenom)
        self._verifier_etat("proposition", "vote")
        self._avancer()

    def vers_dict(self):
        """L'état de la partie, prêt à être envoyé en JSON aux téléphones."""
        chanson = None
        if self.chanson:
            chanson = {
                "titre": self.chanson.titre,
                "proposeur": self.chanson.proposeur.prenom,
                "ont_vote": list(self.chanson.votes),
            }
            if self.etat == "resultat":  # les votes restent secrets avant la fin
                chanson["votes"] = self.chanson.votes
                chanson["gardee"] = self.chanson.gardee
        return {
            "code": self.code,
            "etat": self.etat,
            "hote": self.hote.prenom,
            "joueurs": [{"prenom": j.prenom, "connecte": j.connecte} for j in self.joueurs],
            "joueur_actuel": self.joueur_actuel.prenom if self.joueur_actuel else None,
            "chanson": chanson,
            "gardees": [c.titre for c in self.chansons_gardees],
        }

    # Méthodes internes : le serveur n'a pas à les appeler.

    def _trouver(self, prenom):
        for joueur in self.joueurs:
            if joueur.prenom == prenom:
                return joueur
        raise ErreurJeu("Joueur inconnu.")

    def _verifier_hote(self, prenom):
        if self._trouver(prenom) is not self.hote:
            raise ErreurJeu("Seul l'hôte peut faire ça.")

    def _verifier_etat(self, *etats_permis):
        if self.etat not in etats_permis:
            raise ErreurJeu("Ce n'est pas le moment de faire ça.")

    def _terminer_vote_si_complet(self):
        # Sans aucun vote, on attend : sinon une coupure générale refuserait la chanson.
        if self.etat != "vote" or not self.chanson.votes:
            return
        for joueur in self.joueurs:
            if (joueur.connecte and joueur is not self.chanson.proposeur
                    and joueur.prenom not in self.chanson.votes):
                return
        self.chansons.append(self.chanson)
        self.etat = "resultat"

    def _avancer(self):
        self.chanson = None
        self.tours_joues += 1
        if self.tours_joues == self.nb_tours * len(self.joueurs):
            self.etat = "fin"
        else:
            self.etat = "proposition"
