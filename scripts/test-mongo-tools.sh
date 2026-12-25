#!/usr/bin/env bash
# Run only in the throwaway network-isolated container created by audit-compose.
set -euo pipefail
work=$(mktemp -d)
cd "$work"
mkdir data
mongod --dbpath "$work/data" --bind_ip 127.0.0.1 --port 27017 \
  --logpath "$work/mongod.log" --fork --wiredTigerCacheSizeGB 0.25
trap 'mongod --shutdown --dbpath "$work/data"' EXIT
printf '%s\n' '{"_id":1,"name":"fixture"}' > row.json
mongoimport --db probe --collection rows --file row.json
mongodump --db probe --out backup
bsondump backup/probe/rows.bson > decoded.json
grep -F fixture decoded.json
mongorestore --nsFrom='probe.*' --nsTo='restored.*' backup
mongoexport --db restored --collection rows --out exported.json
grep -F fixture exported.json
mongofiles --db probe put row.json
mongofiles --db probe --local readback.json get row.json
cmp row.json readback.json
timeout 30 mongostat --rowcount 1
timeout 30 mongotop --rowcount 1
