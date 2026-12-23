import pytest

from jeu import ErreurJeu, Partie, nouveau_code


@pytest.fixture
def partie():
    """Partie lancée pour 1 tour : Ana (hôte), Bob, Chloé. C'est à Ana."""
    p = Partie("ABCD", "Ana")
    p.rejoindre("Bob")
    p.rejoindre("Chloé")
    p.lancer("Ana", 1)
    return p


def test_code_de_4_lettres():
    code = nouveau_code({})
    assert len(code) == 4 and code.isalpha() and code.isupper()


def test_code_deja_utilise_est_evite(monkeypatch):
    tirages = iter(["AAAA", "BBBB"])
    monkeypatch.setattr("jeu.random.choices", lambda *a, **k: next(tirages))
    assert nouveau_code({"AAAA": None}) == "BBBB"


def test_partie_complete(partie):
    for prenom, titre in [("Ana", "Un"), ("Bob", "Deux"), ("Chloé", "Trois")]:
        assert partie.joueur_actuel.prenom == prenom
        partie.proposer(prenom, titre)
        for autre in {"Ana", "Bob", "Chloé"} - {prenom}:
            partie.voter(autre, titre != "Deux")
        assert partie.etat == "resultat"
        partie.suivant()
    assert partie.etat == "fin"
    assert partie.joueur_actuel is None
    assert [c.titre for c in partie.chansons_gardees] == ["Un", "Trois"]


def test_plusieurs_tours():
    p = Partie("ABCD", "Ana")
    p.rejoindre("Bob")
    p.lancer("Ana", 2)
    ordre = []
    while p.etat != "fin":
        ordre.append(p.joueur_actuel.prenom)
        p.passer_tour("Ana")
    assert ordre == ["Ana", "Bob", "Ana", "Bob"]


def test_egalite_refuse_la_chanson(partie):
    partie.proposer("Ana", "Un")
    partie.voter("Bob", True)
    partie.voter("Chloé", False)
    assert partie.etat == "resultat"
    assert partie.chansons_gardees == []


def test_prenom_deja_pris_ou_vide():
    p = Partie("ABCD", "Ana")
    for prenom in ["Ana", " ana ", "  "]:
        with pytest.raises(ErreurJeu):
            p.rejoindre(prenom)


def test_nouveau_joueur_refuse_apres_le_debut(partie):
    with pytest.raises(ErreurJeu):
        partie.rejoindre("David")


def test_lancer_conditions():
    p = Partie("ABCD", "Ana")
    with pytest.raises(ErreurJeu):
        p.lancer("Ana", 1)  # seule
    p.rejoindre("Bob")
    with pytest.raises(ErreurJeu):
        p.lancer("Bob", 1)  # pas l'hôte
    with pytest.raises(ErreurJeu):
        p.lancer("Ana", 0)
    assert p.etat == "attente"


def test_proposer_hors_de_son_tour(partie):
    with pytest.raises(ErreurJeu):
        partie.proposer("Bob", "Un")


def test_chanson_deja_proposee(partie):
    partie.proposer("Ana", "Bad Guy")
    partie.voter("Bob", False)
    partie.voter("Chloé", False)
    partie.suivant()
    with pytest.raises(ErreurJeu):
        partie.proposer("Bob", " bad  guy ")
    assert partie.etat == "proposition"


def test_votes_interdits(partie):
    with pytest.raises(ErreurJeu):
        partie.voter("Bob", True)  # rien à voter
    partie.proposer("Ana", "Un")
    with pytest.raises(ErreurJeu):
        partie.voter("Ana", True)  # proposeur
    partie.voter("Bob", True)
    with pytest.raises(ErreurJeu):
        partie.voter("Bob", False)  # deuxième vote
    assert partie.chanson.votes == {"Bob": True}


def test_deconnexion_termine_le_vote(partie):
    partie.proposer("Ana", "Un")
    partie.voter("Bob", True)
    assert partie.etat == "vote"
    partie.deconnecter("Chloé")
    assert partie.etat == "resultat"


def test_retour_avec_le_meme_prenom(partie):
    chloe = partie.joueurs[2]
    partie.deconnecter("Chloé")
    assert partie.rejoindre("chloé") is chloe
    assert chloe.connecte and len(partie.joueurs) == 3


def test_un_retour_ne_permet_pas_de_revoter(partie):
    partie.proposer("Ana", "Un")
    partie.voter("Bob", True)
    partie.deconnecter("Bob")
    partie.rejoindre("Bob")
    with pytest.raises(ErreurJeu):
        partie.voter("Bob", True)


def test_tous_les_votants_deconnectes(partie):
    partie.proposer("Ana", "Un")
    partie.deconnecter("Bob")
    partie.deconnecter("Chloé")
    assert partie.etat == "vote"  # on attend un retour
    partie.passer_tour("Ana")  # ou l'hôte passe
    assert partie.etat == "proposition"
    assert partie.chansons == []


def test_passer_tour_reserve_a_l_hote(partie):
    with pytest.raises(ErreurJeu):
        partie.passer_tour("Bob")
    partie.passer_tour("Ana")
    assert partie.joueur_actuel.prenom == "Bob"


def test_vers_dict_cache_les_votes_en_cours(partie):
    partie.proposer("Ana", "Un")
    partie.voter("Bob", True)
    assert partie.vers_dict()["chanson"] == {
        "titre": "Un", "proposeur": "Ana", "ont_vote": ["Bob"]}
    partie.voter("Chloé", True)
    assert partie.vers_dict()["chanson"]["votes"] == {"Bob": True, "Chloé": True}
    assert partie.vers_dict()["gardees"] == ["Un"]
