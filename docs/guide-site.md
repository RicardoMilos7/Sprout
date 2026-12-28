# Publish the game guide

The **Versioned game guide** workflow builds the tutorials together with the actual searchable `sprout_game` API from Carrot. Its root links to `dev/` (main) and a separate directory for each published GitHub release. Tutorial links to source are pinned to the same full commit, not a moving branch. A missing release artifact or mismatched source receipt fails assembly rather than quietly serving today’s API under yesterday’s URL.

**Preview locally**, from a checkout with the [exact compiler](development.md#get-the-right-compiler), Python 3 and Pandoc (3.x or 2.19+ with sandbox support). Choose a *new* output directory. Commands below build a complete local site for the development version:

```sh
mkdir sprout-site
printf '[]' > sprout-site/releases.json
python3 scripts/game_guide.py versions sprout-site/releases.json > sprout-site/versions.json
python3 scripts/game_guide.py build dev sprout-site/dev
python3 scripts/game_guide.py index sprout-site sprout-site/versions.json
python3 -m http.server --directory sprout-site 8000
```

Open `http://localhost:8000/`, choose the guide, then **Search game API** and search for `Query`. The built pages and search need no account, analytics, external fonts or data service. For a release, check out its exact tag with its matching Carrot pin, and pass the tag instead of `dev` when building. Do not move published release tags; URLs name the source that shipped. Use semantic-version release tags such as `v0.1.0` or `v0.2.0-rc.1`.

**Publish**, if you maintain the repository: select GitHub Actions as the repository’s Pages source and set the repository variable `SPROUT_PUBLISH_DOCS=true`. Run **Versioned game guide** in Actions. The deployment job reports the actual public URL on success. Without opt-in, the workflow uploads the complete Pages artifact but does **not** claim it is hosted. On a release the workflow also rebuilds previous released versions with their own pins. Releases predating the guide builder, if added retroactively, need a separately tested backport; the workflow deliberately fails rather than substituting current documentation.

**Before declaring a tutorial validated for a release**, distinguish (1) generated source/API and hyperlinks, (2) clean-project gameplay and desktop exports from the matching tag, and (3) real [first-use sessions](guide/first-play.md). A successful site build is not evidence that a first-time user has completed either tutorial.
