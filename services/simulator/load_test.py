import sys
import time
import statistics
import requests
from concurrent.futures import ThreadPoolExecutor

URL = "http://localhost:8000/events"
TOTAL = int(sys.argv[1]) if len(sys.argv) > 1 else 500
WORKERS = int(sys.argv[2]) if len(sys.argv) > 2 else 10

payload = {"capteur_id": "load-1", "type": "porte", "valeur": "ouverte", "salle": "B2"}

def un_appel(_):
    debut = time.perf_counter()
    try:
        r = requests.post(URL, json=payload, timeout=10)
        ok = r.status_code == 200
    except requests.RequestException:
        ok = False
    return ok, (time.perf_counter() - debut) * 1000

if __name__ == "__main__":
    print(f"Test: {TOTAL} requetes, {WORKERS} en parallele")
    t0 = time.perf_counter()
    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        resultats = list(ex.map(un_appel, range(TOTAL)))
    duree = time.perf_counter() - t0

    succes = sum(1 for ok, _ in resultats if ok)
    latences = sorted(l for _, l in resultats)
    print(f"Succes: {succes}/{TOTAL}  Erreurs: {TOTAL - succes}")
    print(f"Duree: {duree:.2f}s  Debit: {TOTAL / duree:.1f} req/s")
    print(f"Latence moyenne: {statistics.mean(latences):.1f} ms")
    print(f"Latence p95: {latences[int(len(latences) * 0.95) - 1]:.1f} ms")
    print(f"Latence max: {latences[-1]:.1f} ms")
