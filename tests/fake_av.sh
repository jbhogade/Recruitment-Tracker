#!/bin/sh
# fake antivirus scanner used by the self-check (not part of the portal)
last=""
mode=""
for arg in "$@"; do
  last="$arg"
  case "$arg" in
    --mode=infected) mode="infected" ;;
    --mode=error) mode="error" ;;
    --mode=slow) mode="slow" ;;
    --mode=detect-only) mode="detect-only" ;;
  esac
done
if [ "$mode" = "slow" ]; then sleep 30; exit 0; fi
if [ "$mode" = "error" ]; then echo "scanner database missing" >&2; exit 2; fi
if [ "$mode" = "infect" ] || [ "$mode" = "infected" ] || [ "$mode" = "detect-only" ]; then
  echo "Eicar-Test-Signature FOUND"; exit 1
fi
case "$last" in
  *infected*) echo "Eicar-Test-Signature FOUND"; exit 1 ;;
  *error*)    echo "scanner database missing" >&2; exit 2 ;;
  *)          echo "OK"; exit 0 ;;
esac
