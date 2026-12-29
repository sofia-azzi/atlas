"""Niveau 1 : Inventaire du campus Cisco Catalyst Center.

Interroge Catalyst Center (ou le dossier planb en mode secours), affiche un
tableau récapitulatif des équipements réseau et exporte inventaire.csv.
"""
import csv
from pathlib import Path

import requests

import commun
from commun import DELAI, DOSSIER, executer, param, planb


def jeton():
    """Demande un jeton d'authentification à Catalyst Center et le renvoie."""
    if commun.PLAN_B:
        return planb("dnac_token.json")["Token"]

    url = f"{param('DNAC_URL').rstrip('/')}/dna/system/api/v1/auth/token"
    r = requests.post(
        url,
        auth=(param("DNAC_USER"), param("DNAC_PASSWORD")),
        verify=commun.VERIFIER_TLS,
        timeout=DELAI,
    )
    r.raise_for_status()
    return r.json()["Token"]


def lire(chemin, token, fichier_planb):
    """Envoie un GET avec X-Auth-Token et renvoie la liste contenue dans response.

    En mode plan B, lit directement le fichier JSON enregistré dans planb/.
    """
    if commun.PLAN_B:
        donnees = planb(fichier_planb)
    else:
        url = f"{param('DNAC_URL').rstrip('/')}{chemin}"
        entetes = {
            "X-Auth-Token": token,
            "Accept": "application/json",
        }
        r = requests.get(
            url,
            headers=entetes,
            verify=commun.VERIFIER_TLS,
            timeout=DELAI,
        )
        r.raise_for_status()
        donnees = r.json()

    return donnees.get("response", [])


def equipements(token):
    """Récupère la liste des équipements réseau gérés par Catalyst Center."""
    return lire("/dna/intent/api/v1/network-device", token, "dnac_network_device.json")


def _ligne_equipement(eq):
    """Extrait les 5 colonnes normalisées d'un équipement."""
    return [
        eq.get("hostname") or "-",
        eq.get("managementIpAddress") or "-",
        eq.get("platformId") or eq.get("type") or "-",
        eq.get("softwareVersion") or "-",
        eq.get("reachabilityStatus") or "-",
    ]


def afficher_tableau(liste):
    """Affiche un tableau aligné : nom, adresse IP, modèle, version, état."""
    entetes = ["Nom", "Adresse IP", "Modèle", "Version", "État"]
    lignes = [_ligne_equipement(eq) for eq in liste]
    largeurs = [
        max(len(entetes[i]), *(len(str(l[i])) for l in lignes)) if lignes else len(entetes[i])
        for i in range(len(entetes))
    ]

    format_ligne = "  ".join(f"{{:<{w}}}" for w in largeurs)
    print(format_ligne.format(*entetes))
    print("  ".join("-" * w for w in largeurs))
    for ligne in lignes:
        print(format_ligne.format(*ligne))


def exporter_csv(liste, chemin=None):
    """Exporte la liste des équipements dans inventaire.csv (séparateur ';')."""
    destination = Path(chemin) if chemin else DOSSIER / "inventaire.csv"
    entetes = ["Nom", "Adresse IP", "Modèle", "Version", "État"]
    with destination.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f, delimiter=";")
        writer.writerow(entetes)
        for eq in liste:
            writer.writerow(_ligne_equipement(eq))
    return destination


def main(chemin_csv=None):
    """Exécute l'inventaire complet : authentification, affichage et export CSV."""
    token = jeton()
    liste = equipements(token)
    afficher_tableau(liste)
    fichier = exporter_csv(liste, chemin=chemin_csv)
    print(f"\n{len(liste)} équipements · fichier : {fichier.name}")
    return liste


if __name__ == "__main__":
    executer(main)
