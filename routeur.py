"""Niveau 3 : Configuration et vérification d'un routeur IOS XE par API.

Utilise RESTCONF (JSON / YANG ietf-interfaces) pour lire, créer, vérifier et
supprimer la Loopback de l'étudiant, ainsi que NETCONF (SSH port 830 / XML)
pour relire la configuration filtrée.
"""
import argparse
import copy
import xml.dom.minidom as minidom

import requests
from ncclient import manager
from ncclient.transport.errors import SSHError

import commun
from commun import DELAI, executer, param, planb

HEADERS_RESTCONF = {
    "Accept": "application/yang-data+json",
    "Content-Type": "application/yang-data+json",
}

INTERFACE_INTERDITE = "GigabitEthernet1"

# État simulé en mémoire pour garder la cohérence lors des enchaînements en mode plan B :
# None = utiliser tel quel le fichier planb/restconf_interfaces.json
# True = Loopback de l'étudiant présente ; False = Loopback supprimée
_PLANB_LOOPBACK_PRESENTE = None


def nom_loopback():
    """Renvoie le nom de la Loopback de l'étudiant (ex. E07 -> Loopback107)."""
    return f"Loopback{100 + commun.numero_etudiant()}"


def adresse_loopback():
    """Renvoie l'adresse IP de la Loopback de l'étudiant (ex. E07 -> 10.100.7.1)."""
    return f"10.100.{commun.numero_etudiant()}.1"


def description_loopback():
    """Renvoie la description standard de la Loopback de l'étudiant."""
    return f"Projet Atlas - etudiant {commun.ETUDIANT}"


def _verifier_interface_autorisee(nom):
    """Empêche toute modification ou suppression accidentelle de GigabitEthernet1."""
    if nom.lower() == INTERFACE_INTERDITE.lower():
        raise SystemExit(
            f"Sécurité : interdiction absolue de modifier ou supprimer {INTERFACE_INTERDITE}."
        )


def _url_restconf(ressource):
    host = param("XE_HOST")
    port = param("XE_RESTCONF_PORT", "443")
    return f"https://{host}:{port}/restconf/data/{ressource}"


def _auth_xe():
    return (param("XE_USER"), param("XE_PASSWORD"))


def _corps_loopback():
    """Construit le payload YANG ietf-interfaces pour la Loopback de l'étudiant."""
    return {
        "ietf-interfaces:interface": {
            "name": nom_loopback(),
            "description": description_loopback(),
            "type": "iana-if-type:softwareLoopback",
            "enabled": True,
            "ietf-ip:ipv4": {
                "address": [
                    {
                        "ip": adresse_loopback(),
                        "netmask": "255.255.255.255",
                    }
                ]
            },
        }
    }


def _reinitialiser_etat_planb():
    """Réinitialise l'état simulé en mémoire (utile pour les tests unitaires)."""
    global _PLANB_LOOPBACK_PRESENTE
    _PLANB_LOOPBACK_PRESENTE = None


def lire_hostname():
    """Lit le nom d'hôte du routeur via RESTCONF."""
    if commun.PLAN_B:
        donnees = planb("restconf_hostname.json")
    else:
        r = requests.get(
            _url_restconf("Cisco-IOS-XE-native:native/hostname"),
            auth=_auth_xe(),
            headers=HEADERS_RESTCONF,
            verify=commun.VERIFIER_TLS,
            timeout=DELAI,
        )
        r.raise_for_status()
        donnees = r.json()
    return donnees.get("Cisco-IOS-XE-native:hostname", "Inconnu")


def lister_interfaces():
    """Lit toutes les interfaces configurées via RESTCONF (ietf-interfaces)."""
    if commun.PLAN_B:
        donnees = copy.deepcopy(planb("restconf_interfaces.json"))
        interfaces = donnees.get("ietf-interfaces:interfaces", {}).get("interface", [])
        nom = nom_loopback()
        if _PLANB_LOOPBACK_PRESENTE is True:
            interfaces = [i for i in interfaces if i.get("name") != nom]
            interfaces.append(_corps_loopback()["ietf-interfaces:interface"])
        elif _PLANB_LOOPBACK_PRESENTE is False:
            interfaces = [i for i in interfaces if i.get("name") != nom]
        return interfaces

    r = requests.get(
        _url_restconf("ietf-interfaces:interfaces"),
        auth=_auth_xe(),
        headers=HEADERS_RESTCONF,
        verify=commun.VERIFIER_TLS,
        timeout=DELAI,
    )
    r.raise_for_status()
    donnees = r.json()
    return donnees.get("ietf-interfaces:interfaces", {}).get("interface", [])


def _extraire_adresse(interface):
    """Extrait 'ip/netmask' d'un objet ietf-interfaces:interface."""
    ipv4 = interface.get("ietf-ip:ipv4", {})
    adresses = ipv4.get("address", [])
    if not adresses:
        return "-"
    premiere = adresses[0]
    ip = premiere.get("ip", "")
    masque = premiere.get("netmask", "")
    return f"{ip}/{masque}" if ip else "-"


def loopback_existe():
    """Renvoie le dictionnaire de la Loopback de l'étudiant si elle existe, sinon None."""
    nom = nom_loopback()
    for iface in lister_interfaces():
        if iface.get("name") == nom:
            return iface
    return None


def lire():
    """Action lire : affiche le nom du routeur et le tableau de ses interfaces."""
    hostname = lire_hostname()
    interfaces = lister_interfaces()

    print(f"Routeur : {hostname}")
    entetes = ["Interface", "Adresse", "Active", "Description"]
    lignes = [
        [
            iface.get("name", "-"),
            _extraire_adresse(iface),
            str(iface.get("enabled", False)),
            iface.get("description", ""),
        ]
        for iface in interfaces
    ]
    largeurs = [
        max(len(entetes[i]), *(len(l[i]) for l in lignes)) if lignes else len(entetes[i])
        for i in range(len(entetes))
    ]
    fmt = "  ".join(f"{{:<{w}}}" for w in largeurs)
    print(fmt.format(*entetes))
    print("  ".join("-" * w for w in largeurs))
    for ligne in lignes:
        print(fmt.format(*ligne))
    return hostname, interfaces


def creer():
    """Action creer : crée ou met à jour la Loopback de l'étudiant via RESTCONF PUT."""
    global _PLANB_LOOPBACK_PRESENTE
    nom = nom_loopback()
    _verifier_interface_autorisee(nom)

    if commun.PLAN_B:
        deja = loopback_existe() is not None
        _PLANB_LOOPBACK_PRESENTE = True
        if deja:
            print(f"{nom} : déjà présente (HTTP 204, plan B)")
            return "deja_la"
        print(f"{nom} : créée (HTTP 201, plan B)")
        return "creee"

    r = requests.put(
        _url_restconf(f"ietf-interfaces:interfaces/interface={nom}"),
        auth=_auth_xe(),
        headers=HEADERS_RESTCONF,
        json=_corps_loopback(),
        verify=commun.VERIFIER_TLS,
        timeout=DELAI,
    )
    r.raise_for_status()

    if r.status_code == 201:
        print(f"{nom} : créée (HTTP 201)")
        return "creee"
    print(f"{nom} : déjà présente / mise à jour (HTTP {r.status_code})")
    return "deja_la"


def verifier():
    """Action verifier : relit les interfaces et confirme la Loopback et son IP."""
    nom = nom_loopback()
    ip_attendue = adresse_loopback()
    iface = loopback_existe()

    if not iface:
        print(f"Vérification : {nom} absente")
        return False

    adresses = iface.get("ietf-ip:ipv4", {}).get("address", [])
    ip_trouvee = adresses[0].get("ip") if adresses else None
    masque = adresses[0].get("netmask") if adresses else ""
    desc = iface.get("description", "")

    if ip_trouvee == ip_attendue and masque == "255.255.255.255":
        print(f"Vérification : {nom} {ip_trouvee}/{masque} « {desc} »")
        return True

    print(
        f"Vérification : {nom} trouvée mais adresse non conforme "
        f"({ip_trouvee}/{masque} au lieu de {ip_attendue}/255.255.255.255)"
    )
    return False


def _formater_xml(xml_brut):
    """Indente proprement une chaîne XML en supprimant les lignes vides superflues."""
    doc = minidom.parseString(xml_brut.encode("utf-8"))
    lignes = [l for l in doc.toprettyxml(indent="  ").splitlines() if l.strip()]
    return "\n".join(lignes)


def netconf():
    """Action netconf : lit la Loopback avec get-config filtré et l'affiche en XML."""
    nom = nom_loopback()

    if commun.PLAN_B:
        xml_brut = planb("netconf_loopback.xml")
        xml_lisible = _formater_xml(xml_brut)
        print(xml_lisible)
        return xml_lisible

    filtre = f"""
    <interfaces xmlns="urn:ietf:params:xml:ns:yang:ietf-interfaces">
      <interface>
        <name>{nom}</name>
      </interface>
    </interfaces>
    """

    try:
        with manager.connect(
            host=param("XE_HOST"),
            port=int(param("XE_NETCONF_PORT", "830")),
            username=param("XE_USER"),
            password=param("XE_PASSWORD"),
            hostkey_verify=False,
            device_params={"name": "iosxe"},
            timeout=DELAI,
        ) as session:
            reponse = session.get_config(source="running", filter=("subtree", filtre))
            xml_lisible = _formater_xml(reponse.xml)
            print(xml_lisible)
            return xml_lisible
    except (SSHError, OSError) as exc:
        raise SystemExit(
            f"NETCONF injoignable sur le port {param('XE_NETCONF_PORT', '830')} : {exc}. "
            "Vérifiez vos identifiants ou passez en mode plan B (PLAN_B=1)."
        )


def supprimer():
    """Action supprimer : supprime la Loopback sans erreur si elle est déjà absente."""
    global _PLANB_LOOPBACK_PRESENTE
    nom = nom_loopback()
    _verifier_interface_autorisee(nom)

    if commun.PLAN_B:
        existe = loopback_existe() is not None
        _PLANB_LOOPBACK_PRESENTE = False
        if not existe:
            print(f"{nom} : déjà absente (plan B)")
            return "absente"
        print(f"{nom} : supprimée (HTTP 204, plan B)")
        return "supprimee"

    r = requests.delete(
        _url_restconf(f"ietf-interfaces:interfaces/interface={nom}"),
        auth=_auth_xe(),
        headers=HEADERS_RESTCONF,
        verify=commun.VERIFIER_TLS,
        timeout=DELAI,
    )
    if r.status_code == 404:
        print(f"{nom} : déjà absente (HTTP 404)")
        return "absente"
    r.raise_for_status()
    print(f"{nom} : supprimée (HTTP {r.status_code})")
    return "supprimee"


def main(action=None):
    """Exécute l'action demandée ou enchaîne lire, creer, verifier, netconf."""
    actions = {
        "lire": lire,
        "creer": creer,
        "verifier": verifier,
        "netconf": netconf,
        "supprimer": supprimer,
    }
    if action is None:
        lire()
        print()
        creer()
        verifier()
        print()
        netconf()
        return

    actions[action]()


def _parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description="Configure et vérifie le routeur IOS XE via RESTCONF et NETCONF."
    )
    parser.add_argument(
        "action",
        nargs="?",
        choices=["lire", "creer", "verifier", "netconf", "supprimer"],
        help="Action à exécuter (sans argument : lire, creer, verifier puis netconf).",
    )
    return parser.parse_args(argv)


if __name__ == "__main__":
    args = _parse_args()
    executer(main, args.action)
