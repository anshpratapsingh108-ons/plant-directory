#!/bin/bash
# usage: run.sh <uuid|-> "<sql>"   (runs as the 'authenticated' role with that user id, or as the postgres owner when '-')
PSQL="psql -h /tmp/pgs -p 5544 -U postgres -X -q -A -t -v ON_ERROR_STOP=0 testdb"
if [ "$1" = "-" ]; then echo "$2" | $PSQL 2>&1; else
 printf "set role authenticated;\nselect set_config('request.jwt.claim.sub','%s',false) \\\\g /dev/null\n%s\n" "$1" "$2" | $PSQL 2>&1; fi
