#!/bin/bash
URL="http://localhost:8000"
PASS=0
FAIL=0
PY=$(command -v python || command -v python3)

check() {
  if [ "$2" = "$3" ]; then
    echo "PASS  $1"; PASS=$((PASS+1))
  else
    echo "FAIL  $1  (attendu: $2, obtenu: $3)"; FAIL=$((FAIL+1))
  fi
}

post() {
  curl -s --max-time 5 -o /dev/null -w "%{http_code}" -X POST "$URL/events" \
    -H "Content-Type: application/json" -d "$1"
}

queue_count() {
  docker compose exec -T rabbitmq rabbitmqctl list_queues name messages 2>/dev/null \
    | awk '$1=="sensor.events"{print $2}'
}

wait_rabbit() {
  for i in $(seq 1 40); do
    docker compose exec -T rabbitmq rabbitmq-diagnostics -q check_port_connectivity >/dev/null 2>&1 && { sleep 10; return 0; }
    sleep 2
  done
  return 1
}

wait_gateway() {
  for i in $(seq 1 30); do
    [ "$(curl -s -o /dev/null -w '%{http_code}' $URL/)" = "200" ] && return 0
    sleep 2
  done
  return 1
}

wait_publish() {
  for i in $(seq 1 20); do
    if [ -z "$(docker compose ps --status running -q rabbitmq)" ]; then
      echo "  [rabbitmq arrete, relance...]"
      docker compose up -d rabbitmq >/dev/null 2>&1
      wait_rabbit
    fi
    CODE=$(post "$VALID")
    echo "  essai $i: HTTP $CODE"
    if [ "$CODE" = "200" ]; then
      sleep 2
      docker compose exec -T rabbitmq rabbitmqctl purge_queue sensor.events >/dev/null 2>&1
      return 0
    fi
    sleep 3
  done
  echo "  [ECHEC: la Gateway ne publie toujours pas]"
  return 1
}

VALID='{"capteur_id":"porte-1","type":"porte","valeur":"ouverte","salle":"B2"}'
TEMP='{"capteur_id":"temp-1","type":"temperature","valeur":"22","salle":"B2"}'
BADTYPE='{"capteur_id":"x","type":"portee","valeur":"ouverte","salle":"B2"}'
MISSING='{"capteur_id":"x","type":"porte","valeur":"ouverte"}'

echo "=== 0. Demarrage a zero (docker compose down -v puis up --build) ==="
docker compose down -v >/dev/null 2>&1
docker compose up -d --build >/dev/null 2>&1
wait_rabbit
wait_gateway
wait_publish
check "Gateway repond (GET /)" "200" "$(curl -s -o /dev/null -w '%{http_code}' $URL/)"

echo "=== 1. Validation ==="
check "Event valide -> 200" "200" "$(post "$VALID")"
check "Event temperature -> 200" "200" "$(post "$TEMP")"
check "Type invalide -> 422" "422" "$(post "$BADTYPE")"
check "Champ manquant -> 422" "422" "$(post "$MISSING")"

echo "=== 2. Messages dans RabbitMQ ==="
sleep 3
check "Queue sensor.events contient 2 messages" "2" "$(queue_count)"

echo "=== 3. Persistance ==="
docker compose restart rabbitmq >/dev/null 2>&1
wait_rabbit
check "Apres restart de RabbitMQ: toujours 2 messages" "2" "$(queue_count)"
docker compose down >/dev/null 2>&1
docker compose up -d >/dev/null 2>&1
wait_rabbit
wait_gateway
check "Apres down puis up: toujours 2 messages" "2" "$(queue_count)"

echo "=== 4. Panne RabbitMQ ==="
docker compose stop rabbitmq >/dev/null 2>&1
check "RabbitMQ arrete -> 503" "503" "$(post "$VALID")"
docker compose start rabbitmq >/dev/null 2>&1
wait_rabbit
CODE="000"
for i in $(seq 1 15); do
  CODE=$(post "$VALID")
  [ "$CODE" = "200" ] && break
  sleep 2
done
check "RabbitMQ relance -> 200 sans redemarrer Gateway" "200" "$CODE"

echo "=== 5. Simulateur (8 secondes) ==="
$PY -u services/simulator/simulator.py > /tmp/sim.log 2>&1 &
SIM=$!
sleep 8
kill $SIM >/dev/null 2>&1
OK=$(grep -c "^200" /tmp/sim.log)
KO=$(grep -c "^422" /tmp/sim.log)
if [ "$OK" -ge 1 ]; then echo "PASS  Simulateur envoie des events ($OK reponses 200)"; PASS=$((PASS+1)); else echo "FAIL  Simulateur n'envoie pas d'events (voir /tmp/sim.log)"; FAIL=$((FAIL+1)); fi
check "Simulateur: aucune reponse 422" "0" "$KO"

echo "=== 6. Test de charge (200 requetes, 5 en parallele) ==="
$PY services/simulator/load_test.py 200 5 > /tmp/load.log 2>&1
cat /tmp/load.log
if grep -q "Succes: 200/200" /tmp/load.log; then echo "PASS  Test de charge 200/200"; PASS=$((PASS+1)); else echo "FAIL  Test de charge"; FAIL=$((FAIL+1)); fi

echo ""
echo "=============================="
echo "Resultat: $PASS PASS, $FAIL FAIL"
echo "=============================="
echo "Pas encore teste: Detection, stockage PostgreSQL (pas encore developpes)"
