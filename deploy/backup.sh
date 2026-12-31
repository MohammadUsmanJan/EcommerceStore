#!/bin/sh
# Daily compressed database dump, keeping KEEP_DAYS days. Copy /backups off the machine as well.
set -u
while true; do
  file="/backups/store-$(date +%Y%m%d-%H%M).dump"
  if pg_dump -Fc -f "$file.part"; then
    mv "$file.part" "$file" && echo "backup written: $file"
  else
    echo "BACKUP FAILED" >&2
    rm -f "$file.part"
  fi
  find /backups -name '*.dump' -mtime +"${KEEP_DAYS:-14}" -delete
  sleep 86400
done
