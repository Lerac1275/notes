#!/usr/bin/env bash
# Claude Code statusline -> "$X.xx | Xx% Context Used | <Win> Xx% Usage"
#
# Runs locally and consumes NO API tokens. Every value is read from the JSON
# payload Claude Code sends on stdin -- nothing extra is requested or generated.

input=$(cat)

# --- Session cost (USD) ---
cost=$(printf '%s' "$input" | jq -r '.cost.total_cost_usd // 0')

# --- Context window usage (pre-calculated, 200k/1M-aware) ---
ctx=$(printf '%s' "$input" | jq -r '(.context_window.used_percentage // 0) | floor')

# --- Account usage: show whichever rate-limit window is closer to its cap. ---
# rate_limits is present only for Claude.ai Pro/Max, after the first API
# response in a session; each window may be independently absent.
usage=$(printf '%s' "$input" | jq -r '
  (.rate_limits.five_hour.used_percentage // -1) as $h |
  (.rate_limits.seven_day.used_percentage // -1) as $w |
  if ($h < 0 and $w < 0) then empty
  elif ($w >= $h) then "Wk \(($w | floor))% Usage"
  else "5h \(($h | floor))% Usage"
  end
')

line=$(printf '$%.2f | %s%% Context Used' "$cost" "$ctx")
[ -n "$usage" ] && line="$line | $usage"
printf '%s' "$line"
