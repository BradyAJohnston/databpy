"""Attributes of data-blocks without an object: the functional API given a data-block,
and the `create_mesh` / `create_curves` / `create_pointcloud` constructors."""

from typing import Any, cast

import bpy
import numpy as np
import pytest

import databpy as db


@pytest.fixture
def mesh():
    return db.create_mesh(np.random.rand(4, 3), faces=[[0, 1, 2, 3]], name="DataMesh")


@pytest.fixture
def curves():
    return db.create_curves(np.random.rand(7, 3), [3, 4], name="DataCurves")


@pytest.fixture
def pointcloud():
    return db.create_pointcloud(np.random.rand(5, 3), name="DataPoints")


# constructors


def test_create_mesh(mesh):
    assert isinstance(mesh, bpy.types.Mesh)
    assert mesh.users == 0
    assert (len(mesh.vertices), len(mesh.edges), len(mesh.polygons)) == (4, 4, 1)
    assert mesh.name not in bpy.data.objects


def test_create_mesh_matches_object():
    verts = np.random.rand(4, 3)
    obj = db.create_mesh_object(verts, faces=[[0, 1, 2, 3]], name="WithObject")
    mesh = db.create_mesh(verts, faces=[[0, 1, 2, 3]], name="WithoutObject")
    assert db.list_attributes(obj) == db.list_attributes(mesh)
    np.testing.assert_allclose(
        db.named_attribute(obj, "position"), db.named_attribute(mesh, "position")
    )


def test_create_curves(curves):
    assert isinstance(curves, bpy.types.Curves)
    assert curves.users == 0
    assert [c.points_length for c in curves.curves] == [3, 4]
    assert db.named_attribute(curves, "position").shape == (7, 3)


def test_create_curves_empty():
    assert len(db.create_curves().curves) == 0
    # adding no curves crashes Blender, so empty sizes must not reach `add_curves`
    assert len(db.create_curves(np.zeros((0, 3)), []).curves) == 0


def test_create_curves_mismatch_creates_nothing():
    n_curves, n_objects = len(bpy.data.hair_curves), len(bpy.data.objects)
    with pytest.raises(ValueError, match="must equal"):
        db.create_curves(np.zeros((4, 3)), [3, 2])
    with pytest.raises(ValueError, match="must equal"):
        db.create_curves_object(np.zeros((4, 3)), [3, 2])
    assert len(bpy.data.hair_curves) == n_curves
    assert len(bpy.data.objects) == n_objects


def test_create_pointcloud(pointcloud):
    assert isinstance(pointcloud, bpy.types.PointCloud)
    assert len(pointcloud.points) == 5
    assert len(db.create_pointcloud().points) == 0
    assert len(db.create_pointcloud(np.zeros((0, 3))).points) == 0


def test_swap_into_existing_object(mesh):
    obj = db.create_object(np.zeros((2, 3)), name="Existing")
    obj.data = mesh
    assert len(db.BlenderObject(obj)) == 4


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
