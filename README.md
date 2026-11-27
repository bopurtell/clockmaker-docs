# Clockmaker in Carteret documentation

The public documentation portal for Hardcaml ASIC, its example project, Silver and Cobalt. [Website](https://bopurtell.github.io/clockmaker-docs/).

## Ownership

Each software repository owns its user-facing Markdown and screenshots. This repository owns presentation, navigation, cross-project content and publishing. `sources.yml` is the explicit public page allowlist and version manifest; private development records belong in the private engineering workspace and are never inputs to the public build.

## Build locally

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python scripts/build.py
python scripts/build.py --serve
```

The build fetches public Git repositories and reads exact pinned commits. For a faster local build, `python scripts/build.py --local ..` reads the same committed objects from sibling checkouts (Cobalt can also be one directory above them). Generated sources and HTML are disposable. Edit the product's Markdown upstream; edit the portal homepage in `docs/index.md`.

## Publish a release

1. Review install instructions, tutorials, guides, CLI/configuration reference, troubleshooting and release notes at the software tag.
2. Add the release tag and its resolved commit SHA to the project's `versions` mapping in `sources.yml`. Existing version pins should remain unchanged. Set `latest` to the released version. Projects without a release use `dev` only.
3. Review the explicit page allowlist and any version-specific extra pages. Use `version_sections` to override the entire section mapping for a version with a different documentation layout, so older releases keep building. Keep implementation tickets, evidence and historical handoffs out of the portal.
4. Run a strict build, review the rendered guides, then open a PR here. A merge to main publishes via GitHub Actions.

The project landing page lists all published versions. Published `latest/` page URLs redirect to the corresponding page in the current release. Public preview content lives under `dev/`. Repository links outside the selected pages are pinned to the same source revision. Historical source documents may still contain obsolete links; fix those at the source in a future release.

Use `archived_versions` to label superseded historical releases and exclude their pages from the portal search. Cobalt's `release-0.1.0a` predates its rename; its original executable and configuration names remain accurate for that binary. Its current documentation is under `v0.1.0/`. Set `legacy_dev: true` when retiring a preview to redirect its existing `dev/` page URLs to the latest release. `legacy_latest` redirects previously published `latest/` URLs to a preview until a named release is available; remove it when setting `latest`.

## Custom domain

The initial site uses GitHub Pages' default URL. To switch to `docs.clockmakerincarteret.com`, verify the domain in GitHub account Pages settings, add a DNS-only CNAME for `docs` pointing to `bopurtell.github.io` in the domain's DNS provider, set the custom domain in this repository's Pages settings, enable HTTPS after certificate provisioning and update `site_url` in `mkdocs.yml`. Keep the Astro blog at the apex domain. Update its navigation link when the custom domain resolves.

PDF manuals and offline HTML bundles are future release outputs of these same Markdown sources.
