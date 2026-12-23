import pytest


@pytest.fixture(autouse=True)
def scenario_name(request, record_xml_attribute):
    marker = request.node.get_closest_marker("scenario")
    if marker:
        record_xml_attribute("name", marker.args[0])
