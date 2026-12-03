import os
import sys

import pytest

# Kanzidou dossier detection l path bach nqdro n importiw main.py
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "services", "detection"))
import main as det  # noqa: E402


@pytest.fixture
def alertes(monkeypatch):
    """Remet le compteur a zero et remplace save_alert par une liste."""
    det.echecs.clear()
    liste = []
    monkeypatch.setattr(det, "save_alert", lambda conn, t, s, m: liste.append((t, s, m)))
    return liste


CONN = None  # save_alert est mocke, donc pas besoin de connexion


def badge(salle, valeur="echec"):
    return {"capteur_id": "badge-1", "type": "badge", "valeur": valeur, "salle": salle}


def fumee(salle, valeur):
    return {"capteur_id": "fumee-1", "type": "fumee", "valeur": valeur, "salle": salle}


# --- Regle INTRUSION ---

def test_trois_echecs_creent_une_alerte(alertes):
    for _ in range(3):
        det.check_rules(CONN, badge("A1"))
    assert alertes == [("INTRUSION", "A1", "3 echecs badge en 1 min")]


def test_deux_echecs_pas_d_alerte(alertes):
    for _ in range(2):
        det.check_rules(CONN, badge("A1"))
    assert alertes == []


def test_succes_ne_compte_pas(alertes):
    for _ in range(5):
        det.check_rules(CONN, badge("A1", valeur="succes"))
    assert alertes == []


def test_salles_comptees_separement(alertes):
    det.check_rules(CONN, badge("A1"))
    det.check_rules(CONN, badge("A1"))
    det.check_rules(CONN, badge("B2"))
    assert alertes == []


def test_compteur_remis_a_zero_apres_alerte(alertes):
    for _ in range(3):
        det.check_rules(CONN, badge("A1"))
    for _ in range(2):
        det.check_rules(CONN, badge("A1"))
    assert len(alertes) == 1


# --- Regle INCENDIE ---

def test_fumee_oui_cree_incendie(alertes):
    det.check_rules(CONN, fumee("B2", "oui"))
    assert alertes == [("INCENDIE", "B2", "Fumee detectee")]


def test_fumee_non_pas_d_alerte(alertes):
    det.check_rules(CONN, fumee("B2", "non"))
    assert alertes == []
