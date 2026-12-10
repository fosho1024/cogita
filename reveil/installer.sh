#!/bin/bash
# Installe le réveil de Cogita! (Worker Cloudflare gratuit, crons toutes les 30 min de 1h à 7h30 Paris).
# Usage : bash "/Users/fosho/Desktop/Claude Code/Cogita/reveil/installer.sh"
set -e
cd "$(dirname "$0")"
export WRANGLER_HIDE_BANNER=true
echo "1/3 · Connexion à Cloudflare"
if ! npx -y wrangler@4 whoami 2>/dev/null | grep -q "associated with the email"; then
  echo "   Une page Cloudflare va s'ouvrir : clique « Allow », puis reviens ici."
  npx -y wrangler@4 login
fi
echo "2/3 · Jeton GitHub (saisie masquée, rien à l'écran ni dans l'historique)"
read -r -s -p "   Colle le jeton GitHub (github_pat_…) puis Entrée : " T; echo
[ -z "$T" ] && { echo "   Rien collé, on arrête."; exit 1; }
code=$(curl -s -o /dev/null -w "%{http_code}" -H "Authorization: Bearer $T" https://api.github.com/repos/fosho1024/cogita/actions/workflows/nuit.yml)
[ "$code" = "200" ] || { echo "   GitHub refuse ce jeton (code $code). Vérifie qu'il donne accès au dépôt cogita, puis relance."; exit 1; }
echo "   Jeton accepté par GitHub."
echo "3/3 · Mise en ligne du Worker cogita-reveil"
npx -y wrangler@4 deploy
printf '%s' "$T" | npx -y wrangler@4 secret put GITHUB_TOKEN
unset T
echo "C'est bon : cogita-reveil tourne toutes les 30 min de 1h à 7h30 (Paris). Alerte = issue GitHub (mail) si le site n'est pas construit à 6h45."
