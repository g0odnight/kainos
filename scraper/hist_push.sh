#!/usr/bin/env bash
# Atnaujina tik nurodytus failus šakoje hist (kitų darbų failai paliekami). Šaka laikoma vieno įrašo (be istorijos),
# todėl rašoma su --force-with-lease: jei kitas darbas ką tik įrašė, bandoma iš naujo su jo failais.
# Naudojimas: GH_TOKEN=… HIST_BRANCH=hist scraper/hist_push.sh scraper/history_lt.json scraper/rimi_dates.json
set -u
BR="${HIST_BRANCH:-hist}"
URL="https://x-access-token:${GH_TOKEN}@github.com/${GITHUB_REPOSITORY}.git"
have=0; for f in "$@"; do [ -s "$f" ] && have=1; done
[ "$have" = 1 ] || { echo "nėra ką įrašyti"; exit 0; }
for try in 1 2 3 4 5; do
  rm -rf /tmp/hist && mkdir -p /tmp/hist
  base=$(git ls-remote "$URL" "refs/heads/$BR" | cut -f1)
  if [ -n "$base" ]; then git fetch -q "$URL" "$BR" && git archive FETCH_HEAD | tar -x -C /tmp/hist; fi
  for f in "$@"; do [ -s "$f" ] && cp "$f" /tmp/hist/; done
  if (cd /tmp/hist && git init -q -b "$BR" && git config user.name "price-bot" && git config user.email "price-bot@users.noreply.github.com" \
      && git add -A && git commit -qm "kainų istorija" && git push -q --force-with-lease="$BR:$base" "$URL" "HEAD:$BR"); then
    echo "šaka $BR atnaujinta: $*"; exit 0
  fi
  sleep $((try * 4))
done
echo "šakos $BR atnaujinti nepavyko"; exit 0
