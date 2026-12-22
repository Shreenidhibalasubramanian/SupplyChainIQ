#!/usr/bin/env bash
# Run only on an ephemeral GitHub-hosted runner with a clean checkout.
set -euo pipefail
[[ "${GITHUB_ACTIONS:-}" == true && "${DATA_MODE:-}" == demo && ! -e .env ]]

docker compose version
python3 scripts/configure.py
mkdir -p data/raw
docker compose config --quiet
docker compose up --build -d

docker compose up --no-deps --wait --wait-timeout 90 api
docker compose ps --all
test "$(docker inspect -f '{{.State.ExitCode}}' "$(docker compose ps -aq pipeline)")" = 0
for service in db api; do
  test "$(docker inspect -f '{{.State.Health.Status}}' "$(docker compose ps -q "$service")")" = healthy
done
docker compose exec -T db sh -euc '
  psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "
    SELECT version(), (SELECT count(*) FROM gold.fact_orders) AS orders,
           (SELECT count(*) FROM gold.fact_order_items) AS items;"
'
docker compose exec -T api python -m scripts.verify > "$RUNNER_TEMP/verification.json"
cat "$RUNNER_TEMP/verification.json"

python3 scripts/ci/http_smoke.py

# Keep the automation package separate from the app's optional embedded database.
cp scripts/ci/dashboard.mjs "$RUNNER_TEMP/"
cd "$RUNNER_TEMP"
npm install --no-save --ignore-scripts --no-audit --no-fund playwright-core@1.56.1
node dashboard.mjs
