#!/usr/bin/env bash
# S66: background GitLab snapshot retry (the WAF/rate-limit class).
# Pushes refs/heads/gl-s66b (the final S66 tree) to GitLab main.
cd /home/z/work/jsr || exit 1
C=$(git rev-parse refs/heads/gl-s66b 2>/dev/null)
[ -z "$C" ] && C=$(git rev-parse HEAD)
for i in $(seq 1 20); do
  out=$(git push gitlab "gl-s66b:main" 2>&1 | tail -1)
  echo "$(date -u +%H:%M:%SZ) attempt $i: $out" >> /tmp/gl_retry.log
  echo "$out" | grep -qE "main|up-to-date|->" && { echo "PUSHED" >> /tmp/gl_retry.log; exit 0; }
  sleep 300
done
echo "GAVE UP after 20" >> /tmp/gl_retry.log
