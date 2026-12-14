# Hex-Accessibility
This method narrative focuses on local accessibility using the existing road network: main roads, provincial roads and municipal roads. The method shows whether surrounding areas and locations can be reached by road. It also shows how accessibility changes when parts of the road network become unavailable because of extreme rainfall.

## Local RA2CE source

The RA2CE package source is included in [`vendor/ra2ce`](vendor/ra2ce), so it can be edited in this repository. It was copied from [Deltares/ra2ce](https://github.com/Deltares/ra2ce) at commit `cbb8a9ed632290e8472cf45f7904bb4f9a7b6bb4` (version 1.2.2). The package is licensed under GPL-3.0-or-later; see [`vendor/ra2ce/LICENSE`](vendor/ra2ce/LICENSE).

## Notebook environment

The notebooks use the Conda environment defined in [`environment.yml`](environment.yml). Install Miniforge or another Conda distribution, then run these commands from the repository root:

```powershell
conda env create -f environment.yml
conda activate hex-accessibility
python -m pip install -e .\vendor\ra2ce
python -m ipykernel install --user --name hex-accessibility --display-name "Python (Hex Accessibility)"
```

The editable install uses the in-repository RA2CE source and installs its declared dependencies. In VS Code, select the `Python (Hex Accessibility)` kernel for the notebooks.

The OSMnx-based graph simplification preserves original line vertices when
merging graph edges. To regenerate older outputs with this change, use a fresh
output directory: existing graph files are reused when
`reuse_network_output=True`. Setting it to `False` removes the existing
`static/output_graph` directory and its contents before rebuilding.
