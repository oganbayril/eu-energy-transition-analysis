"""The notebooks run from start to finish.

Notebook 05 is left out because it downloads live data from Eurostat. Its result,
the country_panel table, is checked in test_data.py.
"""
import nbformat
import pytest
from nbclient import NotebookClient

NOTEBOOKS = ["01_cleaning", "02_eda", "03_time_series", "04_forecasting", "06_modeling"]


@pytest.mark.parametrize("name", NOTEBOOKS)
def test_notebook_runs(project_copy, name):
    folder = project_copy / "notebooks"
    notebook = nbformat.read(folder / f"{name}.ipynb", as_version=4)
    NotebookClient(notebook, timeout=120, resources={"metadata": {"path": str(folder)}}).execute()
