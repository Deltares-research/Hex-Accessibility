# Hex-Accessibility
This method narrative focuses on local accessibility using the existing road network: main roads, provincial roads and municipal roads. The method shows whether surrounding areas and locations can be reached by road. It also shows how accessibility changes when parts of the road network become unavailable because of extreme rainfall.

## Local RA2CE source

The RA2CE package source is included in [`vendor/ra2ce`](vendor/ra2ce), so it can be edited in this repository. It was copied from [Deltares/ra2ce](https://github.com/Deltares/ra2ce) at commit `cbb8a9ed632290e8472cf45f7904bb4f9a7b6bb4` (version 1.2.2). The package is licensed under GPL-3.0-or-later; see [`vendor/ra2ce/LICENSE`](vendor/ra2ce/LICENSE).

From the repository root, install it into the active Python environment in editable mode:

```powershell
python -m pip install -e .\vendor\ra2ce
```

This makes Python import the in-repository RA2CE source, including from the project notebooks, while keeping its dependencies declared by the vendored package.
