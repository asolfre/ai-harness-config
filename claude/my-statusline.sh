#!/bin/sh
input=$(cat)
printf '%s' "$input" | jq -r '
  "[\(.model.display_name)]"
  + (if .effort.level then " \(.effort.level)" else "" end)
  + " | ctx \((.context_window.used_percentage // 0) | floor)%"'
