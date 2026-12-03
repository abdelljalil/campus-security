import random
import time
import requests

URL = "http://localhost:8000/events"
SALLES = ["A1", "B2", "C3"]
CAPTEURS = {
    "porte": ["porte-1", "porte-2"],
    "mouvement": ["mouv-1", "mouv-2"],
    "badge": ["badge-1", "badge-2"],
    "fumee": ["fumee-1"],
    "temperature": ["temp-1"],
}

def envoyer(capteur_id, type_, valeur, salle):
    payload = {"capteur_id": capteur_id, "type": type_, "valeur": valeur, "salle": salle}
    try:
        r = requests.post(URL, json=payload, timeout=5)
        print(r.status_code, payload)
    except requests.RequestException as e:
        print("Erreur:", e)

def evenement_normal():
    type_ = random.choice(list(CAPTEURS))
    capteur = random.choice(CAPTEURS[type_])
    salle = random.choice(SALLES)
    valeurs = {
        "porte": random.choice(["ouverte", "fermee"]),
        "mouvement": random.choice(["detecte", "aucun"]),
        "badge": random.choice(["succes", "succes", "echec"]),
        "fumee": "oui" if random.random() < 0.1 else "non",
        "temperature": str(random.randint(18, 28)),
    }
    envoyer(capteur, type_, valeurs[type_], salle)

def scenario_attaque_badge():
    salle = random.choice(SALLES)
    print(">>> Scenario: 3 badges en echec dans", salle)
    for _ in range(3):
        envoyer("badge-1", "badge", "echec", salle)
        time.sleep(0.5)

if __name__ == "__main__":
    print("Simulateur lance (Ctrl+C pour arreter)")
    while True:
        if random.random() < 0.1:
            scenario_attaque_badge()
        else:
            evenement_normal()
        time.sleep(2)