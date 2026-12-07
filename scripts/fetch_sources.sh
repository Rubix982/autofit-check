#!/bin/sh
# Gets the files the checks read that belong to others: Prior Labs' two blog posts and the launch post's Kaggle chart
# (into sources/raw, checked against the SHA-256 fingerprints taken 7 Dec 2026 13:48 UTC), and Autofit's repository at
# the commit that was read (into sources/autofit). The repository keeps only the fingerprints and the commit id.
# Plain curl and git. It won't overwrite copies that are already there.
#
#     sh scripts/fetch_sources.sh
set -eu
cd "$(dirname "$0")/.."
if [ ! -d sources/autofit ]; then
  git clone --quiet https://github.com/PriorLabs/autofit sources/autofit
  git -C sources/autofit checkout --quiet "$(cut -d' ' -f1 sources/autofit_commit.txt)"
fi
cd sources/raw
if [ -e priorlabs_ai_blog-posts_autofit-release.html ]; then echo "sources/raw already holds the posts; move them away to fetch again"; exit 0; fi
mkdir -p images
get() { curl -fsSL -o "$1" "$2"; }
get priorlabs_ai_blog-posts_autofit-release.html https://priorlabs.ai/blog-posts/autofit-release
get priorlabs_ai_blog-posts_tabpfn-4.html https://priorlabs.ai/blog-posts/tabpfn-4
get images/autofit-kaggle-leaderboard.png https://priorlabs.ai/blog/autofit-release/autofit-kaggle-leaderboard.png
shasum -a 256 -c SHA256SUMS || echo "some files differ from the 7 Dec 2026 copies: Prior Labs has changed them since"
