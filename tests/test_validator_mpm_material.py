# SPDX-FileCopyrightText: Copyright (c) 2026 The Newton Developers
# SPDX-License-Identifier: Apache-2.0

import math
import unittest

from pxr import Sdf, UsdGeom, UsdShade
from validator_test_case import ValidatorTestCase

from newton_usd_schemas import validators

DAMPING_ERROR = "MPMElasticDampingWithoutYoungsModulus"
MATERIAL_ERROR = "MPMPointsMaterialWithoutPhysicsMaterial"


class TestMPMMaterialValidator(ValidatorTestCase):
    validator_name = validators.MPM_MATERIAL_VALIDATOR

    def material(self, path="/Material", *apis):
        prim = UsdShade.Material.Define(self.stage, path).GetPrim()
        for api in apis:
            prim.AddAppliedSchema(api)
        return prim

    def points(self, material=None, path="/Points", purpose=UsdShade.Tokens.allPurpose):
        prim = UsdGeom.Points.Define(self.stage, path).GetPrim()
        prim.ApplyAPI("NewtonPointsDeformableSimAPI")
        if material is not None:
            binding = UsdShade.MaterialBindingAPI.Apply(prim)
            binding.Bind(UsdShade.Material(material), materialPurpose=purpose)
        return prim

    def mpm(self, damping=None, youngs=None):
        prim = self.material("/Material", "NewtonMPMMaterialAPI")
        if damping is not None:
            prim.GetAttribute("newton:mpm:elasticDamping").Set(damping)
        if youngs is not None:
            prim.GetAttribute("newton:mpm:youngsModulus").Set(youngs)
        return prim

    def test_defaults(self):
        """Accept the schema defaults: no damping, and the engine's Young's modulus."""
        self.assertEqual(self.validate(self.mpm()), [])

    def test_damping_with_default_youngs_modulus(self):
        """Accept damping when the -inf sentinel selects the engine's positive default."""
        self.assertEqual(self.validate(self.mpm(damping=0.1)), [])

    def test_damping_with_positive_youngs_modulus(self):
        self.assertEqual(self.validate(self.mpm(damping=0.1, youngs=1e6)), [])

    def test_zero_youngs_modulus_without_damping(self):
        """Accept a zero Young's modulus while there is no damping to scale by it."""
        self.assertEqual(self.validate(self.mpm(youngs=0)), [])

    def test_damping_with_invalid_youngs_modulus(self):
        """Report each Young's modulus that is not -inf or finite and positive, at the modulus."""
        for youngs in [0, -1, math.inf, math.nan]:
            with self.subTest(youngs=youngs):
                prim = self.mpm(damping=0.1, youngs=youngs)
                self.assertEqual(self.validate(prim), [(DAMPING_ERROR, prim.GetAttribute("newton:mpm:youngsModulus").GetPath())])

    def test_error_explains_correction(self):
        """Report an error that names both properties, the prim and the requirement."""
        self.mpm(damping=0.1, youngs=0)
        (finding,) = self.validator.Validate(self.stage.GetPrimAtPath("/Material"))
        message = finding.GetMessage()
        for text in ["newton:mpm:elasticDamping", "newton:mpm:youngsModulus", "/Material", "positive"]:
            self.assertIn(text, message)

    def test_blocked_youngs_modulus_is_unauthored(self):
        """Treat a blocked Young's modulus as unauthored, so the engine default applies."""
        prim = self.mpm(damping=0.1, youngs=0)
        prim.GetAttribute("newton:mpm:youngsModulus").Block()
        self.assertEqual(self.validate(prim), [])

    def test_blocked_damping_is_unauthored(self):
        prim = self.mpm(damping=0.1, youngs=0)
        prim.GetAttribute("newton:mpm:elasticDamping").Block()
        self.assertEqual(self.validate(prim), [])

    def test_material_without_api_is_ignored(self):
        prim = self.material("/Plain")
        prim.CreateAttribute("newton:mpm:elasticDamping", Sdf.ValueTypeNames.Float).Set(0.1)
        prim.CreateAttribute("newton:mpm:youngsModulus", Sdf.ValueTypeNames.Float).Set(0.0)
        self.assertEqual(self.validate(prim), [])

    def test_points_bound_to_supported_materials(self):
        """Accept each material API that Newton's importer reads for points."""
        for api in ["NewtonMPMMaterialAPI", "PhysicsMaterialAPI", "PhysicsVolumeDeformableMaterialAPI"]:
            with self.subTest(api=api):
                stage_material = self.material(f"/{api}", api)
                points = self.points(stage_material, f"/Points_{api}", purpose="physics")
                self.assertEqual(self.validate(points), [])

    def test_points_bound_to_bare_material(self):
        """Report a physics bound material that has none of the supported APIs, at the binding."""
        points = self.points(self.material(), purpose="physics")
        binding = UsdShade.MaterialBindingAPI(points).GetDirectBindingRel("physics")
        self.assertEqual(self.validate(points), [(MATERIAL_ERROR, binding.GetPath())])

    def test_error_names_material_and_apis(self):
        points = self.points(self.material(), purpose="physics")
        (finding,) = self.validator.Validate(points)
        message = finding.GetMessage()
        for text in ["/Points", "/Material", "NewtonMPMMaterialAPI", "PhysicsMaterialAPI", "PhysicsVolumeDeformableMaterialAPI"]:
            self.assertIn(text, message)

    def test_inherited_binding(self):
        """Report a material bound on an ancestor, at the ancestor's binding."""
        parent = UsdGeom.Xform.Define(self.stage, "/Parent").GetPrim()
        UsdShade.MaterialBindingAPI.Apply(parent).Bind(UsdShade.Material(self.material()), materialPurpose="physics")
        points = self.points(path="/Parent/Points")
        binding = UsdShade.MaterialBindingAPI(parent).GetDirectBindingRel("physics")
        self.assertEqual(self.validate(points), [(MATERIAL_ERROR, binding.GetPath())])

    def test_points_without_binding(self):
        self.assertEqual(self.validate(self.points()), [])

    def test_points_bound_to_non_physics_purpose_only(self):
        """Ignore bindings for purposes other than physics."""
        points = self.points(self.material(), purpose="preview")
        self.assertEqual(self.validate(points), [])

    def test_points_without_sim_api_are_ignored(self):
        points = UsdGeom.Points.Define(self.stage, "/Plain").GetPrim()
        UsdShade.MaterialBindingAPI.Apply(points).Bind(UsdShade.Material(self.material()), materialPurpose="physics")
        self.assertEqual(self.validate(points), [])

    def test_selected_by_keywords(self):
        """Select the validator through its topic and schema keywords."""
        self.mpm(damping=0.1, youngs=0)
        for keyword in ["NewtonMPM", "NewtonMPMMaterialAPI", "NewtonPointsDeformableSimAPI"]:
            with self.subTest(keyword=keyword):
                self.assertEqual(self.validate_with_keywords(keyword), [DAMPING_ERROR])

    def test_points_selected_by_keyword(self):
        """Select the validator for Points through the Points schema keyword."""
        self.points(self.material(), purpose="physics")
        self.assertEqual(self.validate_with_keywords("NewtonPointsDeformableSimAPI"), [MATERIAL_ERROR])


if __name__ == "__main__":
    unittest.main()
