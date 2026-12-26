import importlib.util
import pathlib
import sys

import pytest

if importlib.util.find_spec("requests") is None:
    for _sp in pathlib.Path(__file__).resolve().parents[2].glob(".venv/lib/python*/site-packages"):
        sys.path.append(str(_sp))


@pytest.fixture(autouse=True)
def scenario_name(request, record_xml_attribute):
    marker = request.node.get_closest_marker("scenario")
    if marker:
        record_xml_attribute("name", marker.args[0])
