# SPDX-FileCopyrightText: Copyright (c) 2026 The Newton Developers
# SPDX-License-Identifier: Apache-2.0

import unittest

from pxr import Usd, UsdGeom
from validator_test_case import ValidatorTestCase

from newton_usd_schemas import validators

MESH_ERROR = "SdfCollisionWithMeshCollision"
APPROXIMATION_ERROR = "SdfCollisionApproximationIgnored"


class TestSdfCollisionConflictsValidator(ValidatorTestCase):
    validator_name = validators.SDF_COLLISION_CONFLICTS_VALIDATOR

    def setUp(self):
        super().setUp()
        self.prim: Usd.Prim = UsdGeom.Mesh.Define(self.stage, "/Collider").GetPrim()
        self.prim.ApplyAPI("NewtonSDFCollisionAPI")
        self.approximation: Usd.Attribute = self.prim.GetAttribute("physics:approximation")

    def test_sdf_only(self):
        self.assertEqual(self.validate(self.prim), [])

    def test_mesh_collision_api(self):
        self.prim.ApplyAPI("NewtonMeshCollisionAPI")
        self.assertEqual(self.validate(self.prim), [(MESH_ERROR, self.prim.GetPath())])

    def test_mesh_collision_api_with_approximation(self):
        self.prim.ApplyAPI("NewtonMeshCollisionAPI")
        self.approximation.Set("convexHull")
        self.assertEqual(
            sorted(self.validate(self.prim)),
            sorted([(MESH_ERROR, self.prim.GetPath()), (APPROXIMATION_ERROR, self.approximation.GetPath())]),
        )

    def test_approximation_none(self):
        self.prim.ApplyAPI("PhysicsMeshCollisionAPI")
        self.approximation.Set("none")
        self.assertEqual(self.validate(self.prim), [])

    def test_approximation_not_none(self):
        self.prim.ApplyAPI("PhysicsMeshCollisionAPI")
        self.approximation.Set("convexHull")
        self.assertEqual(self.validate(self.prim), [(APPROXIMATION_ERROR, self.approximation.GetPath())])

    def test_blocked_approximation(self):
        self.prim.ApplyAPI("PhysicsMeshCollisionAPI")
        self.approximation.Block()
        self.assertEqual(self.validate(self.prim), [])

    def test_mesh_collision_without_sdf(self):
        prim = UsdGeom.Mesh.Define(self.stage, "/MeshOnly").GetPrim()
        prim.ApplyAPI("NewtonMeshCollisionAPI")
        prim.GetAttribute("physics:approximation").Set("convexHull")
        self.assertEqual(self.validate(prim), [])

    def test_selected_by_keyword(self):
        self.prim.ApplyAPI("NewtonMeshCollisionAPI")
        self.assertEqual(self.validate_with_keywords("NewtonSDFCollisionAPI"), [MESH_ERROR])


if __name__ == "__main__":
    unittest.main()
