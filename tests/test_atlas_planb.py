"""Bonus : Tests automatiques en mode plan B avec pytest.

Couvre les niveaux 1 à 5, la gestion des erreurs de commun.py et l'idempotence
d'atlas.py sans envoyer aucune requête réseau.
"""
from unittest.mock import MagicMock

import pytest
import requests

import atlas
import commun
import datacenter
import inventaire
import routeur
import sante


@pytest.fixture(autouse=True)
def mode_planb_isole(monkeypatch):
    """Force le mode plan B et réinitialise les états simulés avant chaque test."""
    monkeypatch.setattr(commun, "PLAN_B", True)
    monkeypatch.setattr(commun, "ETUDIANT", "E07")
    routeur._reinitialiser_etat_planb()
    datacenter._reinitialiser_etat_planb()
    yield
    routeur._reinitialiser_etat_planb()
    datacenter._reinitialiser_etat_planb()


# --- Niveau 1 : inventaire.py ---

def test_niveau1_jeton_et_equipements_planb(tmp_path):
    token = inventaire.jeton()
    assert "PLAN-B-JETON-FICTIF" in token

    liste = inventaire.equipements(token)
    assert len(liste) == 5
    noms = [e["hostname"] for e in liste]
    assert "atlas-core-01" in noms
    assert "atlas-acc-02" in noms

    fichier_csv = tmp_path / "inventaire.csv"
    inventaire.main(chemin_csv=fichier_csv)
    assert fichier_csv.exists()
    contenu = fichier_csv.read_text(encoding="utf-8-sig")
    assert "Nom;Adresse IP;Modèle;Version;État" in contenu
    assert "atlas-acc-02;10.10.20.82;C9300-24U;17.9.4a;Unreachable" in contenu


# --- Niveau 2 : sante.py ---

def test_niveau2_rapport_sante_et_alertes(tmp_path):
    sortie = tmp_path / "rapport_sante.md"
    contenu, alertes, chemin = sante.main(seuil=80, fichier_sortie=sortie)

    assert chemin.exists()
    assert len(alertes) == 3
    assert any("75" in a and "80" in a for a in alertes)
    assert any("atlas-acc-02" in a for a in alertes)
    assert any("2 incident(s)" in a for a in alertes)

    # Vérifie les 4 sections attendues et l'exclusion de l'incident résolu
    for section in ("## Alertes", "## Équipements", "## Clients", "## Incidents ouverts"):
        assert section in contenu
    assert "Authentication failure" not in contenu
    assert contenu.index("| P1 |") < contenu.index("| P2 |") < contenu.index("| P3 |")


def test_niveau2_seuil_100_et_score_client_moins_un(tmp_path):
    sortie = tmp_path / "rapport_100.md"
    _, alertes, _ = sante.main(seuil=100, fichier_sortie=sortie)
    assert any("sous le seuil de 100" in a for a in alertes)
    assert sante.formater_score_client(-1) == "Aucun client"
    assert sante.formater_score_client(86) == "86/100"


def test_niveau2_webex_bonus_planb(tmp_path, capsys):
    sortie = tmp_path / "rapport_webex.md"
    sante.main(seuil=80, fichier_sortie=sortie, publier_webex=True)
    out = capsys.readouterr().out
    assert "Webex : envoi simulé" in out


# --- Niveau 3 : routeur.py ---

def test_niveau3_calcul_loopback_et_protection_gige1(monkeypatch):
    monkeypatch.setattr(commun, "ETUDIANT", "E57")
    assert routeur.nom_loopback() == "Loopback157"
    assert routeur.adresse_loopback() == "10.100.57.1"

    with pytest.raises(SystemExit, match="GigabitEthernet1"):
        routeur._verifier_interface_autorisee("GigabitEthernet1")


def test_niveau3_cycle_complet_et_netconf():
    hostname, interfaces = routeur.lire()
    assert hostname == "Cat8000V"
    assert len(interfaces) == 5

    # Suppression -> absence -> création -> deuxième création (idempotence) -> vérification
    assert routeur.supprimer() == "supprimee"
    assert routeur.supprimer() == "absente"
    assert routeur.verifier() is False

    assert routeur.creer() == "creee"
    assert routeur.creer() == "deja_la"
    assert routeur.verifier() is True

    xml_out = routeur.netconf()
    assert "<name>Loopback107</name>" in xml_out
    assert "<ip>10.100.7.1</ip>" in xml_out


# --- Niveau 4 : datacenter.py ---

def test_niveau4_modele_et_cycle_tenant(monkeypatch):
    monkeypatch.setattr(commun, "ETUDIANT", "E50")
    assert datacenter.nom_tenant() == "Atlas-E50"
    assert datacenter.sous_reseau_tenant() == "10.150.1.1/24"

    modele = datacenter.modele_tenant()
    assert modele["fvTenant"]["attributes"]["name"] == "Atlas-E50"
    classes_enfants = [next(iter(c.keys())) for c in modele["fvTenant"]["children"]]
    assert classes_enfants == ["fvCtx", "fvBD", "vzFilter", "vzBrCP", "fvAp"]

    monkeypatch.setattr(commun, "ETUDIANT", "E07")
    session = datacenter.connexion()
    assert "Atlas-E07" in datacenter.lister_tenants(session)

    assert datacenter.supprimer(session) == "supprime"
    assert datacenter.supprimer(session) == "absent"
    assert datacenter.verifier(session) == []

    assert datacenter.deployer(session) == 200
    objets = datacenter.verifier(session)
    assert len(objets) == 5


# --- Niveau 5 : atlas.py ---

def test_niveau5_orchestration_et_idempotence(capsys):
    # Nettoyage initial pour partir d'un état propre
    atlas.main(["nettoyer"])
    out = capsys.readouterr().out
    assert "Loopback107 supprimée" in out
    assert "Atlas-E07 supprimé" in out

    # Deuxième nettoyage : idempotent sans erreur
    atlas.main(["nettoyer"])
    out = capsys.readouterr().out
    assert "Loopback107 déjà absente" in out
    assert "Atlas-E07 déjà absent" in out

    # État absent
    etat = atlas.main(["etat"])
    assert etat == {"loopback_presente": False, "tenant_present": False}
    capsys.readouterr()

    # Premier déploiement : créé
    assert atlas.main(["deployer"]) is True
    out = capsys.readouterr().out
    assert "1/3 Routeur      : Loopback107 créée" in out
    assert "2/3 Datacenter   : Atlas-E07 créé" in out
    assert "3/3 Vérification : conforme (5 objets ACI relus)" in out

    # Deuxième déploiement : déjà là (idempotence)
    assert atlas.main(["deployer"]) is True
    out = capsys.readouterr().out
    assert "1/3 Routeur      : Loopback107 déjà là" in out
    assert "2/3 Datacenter   : Atlas-E07 déjà là" in out
    assert "3/3 Vérification : conforme (5 objets ACI relus)" in out

    # État présent
    etat = atlas.main(["etat"])
    assert etat == {"loopback_presente": True, "tenant_present": True}


def test_niveau5_aide_argparse():
    parser = atlas.construire_parser()
    aide = parser.format_help()
    for cmd in ("inventaire", "sante", "deployer", "etat", "nettoyer"):
        assert cmd in aide


# --- Gestion des erreurs réseau (commun.executer) ---

def test_commun_executer_messages_clairs():
    reponse_401 = MagicMock(status_code=401)
    err_401 = requests.exceptions.HTTPError(response=reponse_401)

    with pytest.raises(SystemExit, match="401"):
        commun.executer(lambda: (_ for _ in ()).throw(err_401))

    with pytest.raises(SystemExit, match="plan B"):
        commun.executer(lambda: (_ for _ in ()).throw(requests.exceptions.Timeout()))

    with pytest.raises(SystemExit, match="injoignable"):
        commun.executer(lambda: (_ for _ in ()).throw(requests.exceptions.ConnectionError()))
