#!/bin/bash
# grow a planning queue's lane set once the co-tenant stream has finished: grow.sh QDIR "NEW_LANE_CPUS" PROBE   (PROBE = shell test that is true while the co-tenant still runs)
Q=$1; NEW=$2; PROBE=$3
while bash -c "$PROBE"; do sleep 600; done
echo "$NEW" > $Q/ctl/lane_cpus; echo $(echo $NEW | wc -w) > $Q/ctl/max_lanes; echo "$(date -u +%FT%TZ) GROW lanes -> $NEW" >> $Q/runner.log
