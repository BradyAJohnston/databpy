"""Attributes of data-blocks without an object, through the functional API."""

from typing import Any, cast

import bpy
import numpy as np
import pytest

import databpy as db


@pytest.fixture
def mesh():
    mesh = bpy.data.meshes.new("DataMesh")
    mesh.from_pydata(np.random.rand(4, 3).tolist(), [], [[0, 1, 2, 3]])
    return mesh


@pytest.fixture
def curves():
    curves = bpy.data.hair_curves.new("DataCurves")
    curves.add_curves([3, 4])
    db.store_named_attribute(curves, np.random.rand(7, 3), "position")
    return curves


@pytest.fixture
def pointcloud():
    pointcloud = bpy.data.pointclouds.new("DataPoints")
    pointcloud.resize(5)
    return pointcloud


# the functional API given a data-block


@pytest.mark.parametrize("fixture", ["mesh", "curves", "pointcloud"])
def test_functional_api(fixture, request):
    data = request.getfixturevalue(fixture)
    n = len(db.named_attribute(data, "position"))
    db.store_named_attribute(data, db.int32(np.arange(n)), "id")
    assert "id" in db.list_attributes(data)
    np.testing.assert_array_equal(db.named_attribute(data, "id"), np.arange(n))
    assert db.named_attribute(data, "id", atype=db.int32).dtype == np.int32
    db.remove_named_attribute(data, "id")
    assert "id" not in db.list_attributes(data)


def test_functional_api_domain(curves):
    db.store_named_attribute(curves, db.float32([1.0, 2.0]), "w", domain="CURVE")
    assert curves.attributes["w"].domain == "CURVE"


def test_evaluate_needs_an_object(mesh):
    with pytest.raises(TypeError, match="Only objects can be evaluated"):
        db.named_attribute(mesh, "position", evaluate=True)
    with pytest.raises(TypeError, match="Only objects can be evaluated"):
        db.list_attributes(mesh, evaluate=True)
    with pytest.raises(TypeError, match="Only objects can be evaluated"):
        db.evaluate_object(mesh)


def test_missing_attribute_names_the_data_block(mesh):
    with pytest.raises(db.AttributeNotFoundError, match="Mesh 'DataMesh'"):
        db.named_attribute(mesh, "missing")
    with pytest.raises(db.AttributeNotFoundError, match="Mesh 'DataMesh'"):
        db.remove_named_attribute(mesh, "missing")


def test_unsupported_type_raises():
    material = bpy.data.materials.new("NotGeometry")
    with pytest.raises(TypeError, match="data-block"):
        db.named_attribute(cast(Any, material), "position")


# arrays read from a data-block


def test_array_writes_back(mesh):
    pos = db.AttributeArray(mesh, "position")
    pos[:, 2] = 5.0
    np.testing.assert_allclose(db.named_attribute(mesh, "position")[:, 2], 5.0)


def test_array_follows_rename(mesh):
    pos = db.AttributeArray(mesh, "position")
    mesh.name = "Renamed"
    pos[0] = [1, 2, 3]
    np.testing.assert_allclose(db.named_attribute(mesh, "position")[0], [1, 2, 3])
    assert "mesh='Renamed'" in repr(pos)
    assert "object='None'" in repr(pos)


def test_array_after_removal_raises(mesh):
    pos = db.AttributeArray(mesh, "position")
    bpy.data.meshes.remove(mesh)
    with pytest.raises(db.LinkedObjectError, match="data-block 'DataMesh'"):
        pos[0] = 1.0
    # printing still works once the data-block is gone
    assert "DataMesh" in repr(pos)
