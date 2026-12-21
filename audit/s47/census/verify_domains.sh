#!/bin/bash
# verify_domains.sh — fetch each candidate domain root, grep for the
# company name + city tokens (the HIGH-confidence verification pass).
UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
while IFS='|' read -r lic domain grep1 grep2; do
  out=$(timeout 20 curl -sL -A "$UA" "https://$domain" 2>/dev/null | tr '\n' ' ')
  if [ -z "$out" ]; then
    echo "$lic|$domain|FETCH-EMPTY"
  else
    hit1=$(echo "$out" | grep -oi "$grep1" | head -1)
    hit2=$(echo "$out" | grep -oi "$grep2" | head -1)
    echo "$lic|$domain|$(echo "$out" | wc -c)|name:${hit1:-NONE}|city:${hit2:-NONE}"
  fi
done < domain_verify_list.txt
