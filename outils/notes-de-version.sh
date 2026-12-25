#!/usr/bin/env bash
# Les notes d'une version, prises dans CHANGELOG.md : notes-de-version.sh v1.0.0
# S'arrête si l'étiquette, plugin.toml, Cargo.toml et CHANGELOG.md ne disent pas
# la même version, ou si le titre du CHANGELOG n'a pas encore de date.
set -euo pipefail
cd "$(dirname "$0")/.."
version="${1#v}"
for fichier in plugin/plugin.toml convertisseur/Cargo.toml; do
  ici=$(sed -n 's/^version = "\(.*\)"$/\1/p' "$fichier" | head -n 1)
  if [ "$ici" != "$version" ]; then
    echo "$fichier : version $ici, étiquette $version" >&2
    exit 1
  fi
done
notes=$(awk -v titre="## $version (20" '
  index($0, "## ") == 1 { dedans = (index($0, titre) == 1); next }
  dedans { print }' CHANGELOG.md)
if [ -z "${notes//[[:space:]]/}" ]; then
  echo "CHANGELOG.md : pas de titre « ## $version (date) », ou rien en dessous" >&2
  exit 1
fi
printf '%s\n' "$notes"
