#!/bin/bash
# Demo of the three domains: the page of one round of forecast times, made on the laptop from the page data on sv7.
# The round was made on sv7 by three_domains_forecast_times.sh (MEMBERS=1) and then by
# three_domains_louisiana_other_mapping_model.sh with the tag mapping_model_with_bertha (Louisiana100m from the mapping model
# with Tropical Storm Bertha in the training). Steps here, as for the forecast times of 17 December 2026:
#   1  fetch the page data of the forecast of the product and of the members HRRR, RAP, GFS (one connection, read only)
#   2  river level between gauges into each of the four files   (river_line_into_page_data.py)
#   3  the members into the page data of the product            (ensemble/members_into_page_data.py)
#   4  the page                                                 (floodmap_three_domains_page.py)
# New local folder only (data/p2m_three_domains_v1/<ROUND>/); nothing on sv7 is written to. The Artifact is updated by hand afterwards.
# Usage: bash scripts/p2m/three_domains_demo_page_from_sv7.sh ROUND NAME
#   ROUND  folder of the round in sv7 three_domains_demo_v1/ (e.g. forecast_times_20261218T00)
#   NAME   name of the page data of the other-mapping-model script (page_data/NAME.json.gz)
set -eu
ROUND=$1; NAME=$2; cd "$(dirname "$0")/../.."
L=data/p2m_three_domains_v1/$ROUND; test ! -e $L; mkdir -p $L
S=/data/ywan245/subdomainLSTM/three_domains_demo_v1/$ROUND; E=ensemble_hrrr_rap_gfs_louisiana_mapping_model_with_bertha
export MSYS_NO_PATHCONV=1
/c/Windows/System32/OpenSSH/ssh.exe -n -o BatchMode=yes -o ConnectTimeout=120 -p 2525 -i C:/Users/YIXUAN~1/.ssh/id_ed25519 ywan245@comsrv7.cct.lsu.edu \
  "cd $S && tar cf - page_data/$NAME.json.gz $E/page_data/three_domains_member_HRRR.json.gz $E/page_data/three_domains_member_RAP.json.gz $E/page_data/three_domains_member_GFS.json.gz" > $L/fetched.tar
(cd $L && tar xf fetched.tar && mv page_data/$NAME.json.gz product.json.gz && for p in HRRR RAP GFS; do mv $E/page_data/three_domains_member_$p.json.gz member_$p.json.gz; done)
R=data/p2m_three_domains_v1/river_line_v1
python scripts/p2m/river_line_into_page_data.py --data $L/product.json.gz --dir $R --out $L/product_with_rivers.json.gz | tail -n 2
for p in HRRR RAP GFS; do python scripts/p2m/river_line_into_page_data.py --data $L/member_$p.json.gz --dir $R --out $L/member_${p}_with_rivers.json.gz | tail -n 1; done
python scripts/p2m/ensemble/members_into_page_data.py --data $L/product_with_rivers.json.gz --member HRRR=$L/member_HRRR_with_rivers.json.gz --member RAP=$L/member_RAP_with_rivers.json.gz \
  --member GFS=$L/member_GFS_with_rivers.json.gz --out $L/with_rivers_and_members.json.gz | tail -n 3
python scripts/p2m/floodmap_three_domains_page.py --data $L/with_rivers_and_members.json.gz --out $L/page.html --louisiana-training "the Ida, Francine and Bertha runs and operational forecast cycles"
ls -la $L/page.html
