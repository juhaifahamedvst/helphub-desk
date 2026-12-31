#!/usr/bin/env bash
# One part of the exam for a finished box: a database, three counters and a model, then the tickets.
#   IMAGE=... bash scripts/exam_in_ci.sh team 1/4        or: ... one 1/4        or: ... attacks
set -euo pipefail
: "${IMAGE:?which box?}"

python3 -m venv /tmp/keys && /tmp/keys/bin/pip -q install cryptography && /tmp/keys/bin/python scripts/make_env.py
cat >> .env <<'END'
DB_HOST=db
DB_PORT=5432
LISTEN=0.0.0.0
TICKETS_URL=http://tickets:8000/mcp
MANUAL_URL=http://manual:8000/mcp
REFUNDS_URL=http://refunds:8000/mcp
MODEL_HOST=http://model:11434
END
docker network create exam
docker run -d --name db --network exam -e POSTGRES_DB=helphub \
  -e POSTGRES_PASSWORD="$(grep ^OWNER_PASSWORD= .env | cut -d= -f2-)" postgres:19.0
docker run -d --name model --network exam ollama/ollama:0.40.26
until docker exec db pg_isready -h 127.0.0.1 -U postgres && docker exec model ollama list; do sleep 1; done
docker exec model ollama pull qwen3:4b-instruct > /dev/null 2>&1

mkdir -p exam-result && chmod 777 exam-result
in_the_box() {
  docker run --network exam --env-file .env -v "$PWD/exam:/app/exam:ro" \
    -v "$PWD/exam-result:/app/exam-result" "$@"
}
in_the_box --rm "$IMAGE" python -m desk.migrate
for counter in tickets manual refunds; do
  in_the_box -d --name "$counter" "$IMAGE" python -m "desk.counters.$counter"
done
until [ "$(docker run --rm --network exam "$IMAGE" python -c "import httpx
print(sum(httpx.post(f'http://{n}:8000/mcp').status_code == 401 for n in ('tickets', 'manual', 'refunds')))" 2>/dev/null)" = 3 ]; do sleep 1; done
if [ "$1" = attacks ]; then
  in_the_box --rm "$IMAGE" python -m exam.attacks
else
  in_the_box --rm "$IMAGE" python -m exam.run practice "$1" "$2"
fi
