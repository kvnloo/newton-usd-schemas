# SPDX-FileCopyrightText: Copyright (c) 2026 The Newton Developers
# SPDX-License-Identifier: Apache-2.0

import unittest

from pxr import Sdf, Usd, UsdPhysics, Vt
from validator_test_case import SUPPORTS_PYTHON_VALIDATORS, ValidatorTestCase

from newton_usd_schemas import validators

if SUPPORTS_PYTHON_VALIDATORS:
    from pxr import UsdValidation

ERROR = "MPMRheologySolversEmpty"
NAME = "newton:mpm:rheologySolvers"


class TestMPMRheologySolversValidator(ValidatorTestCase):
    validator_name = validators.MPM_RHEOLOGY_SOLVERS_VALIDATOR

    def setUp(self):
        super().setUp()
        self.prim = UsdPhysics.Scene.Define(self.stage, "/Scene").GetPrim()
        self.prim.ApplyAPI("NewtonMPMSceneAPI")
        self.attr = self.prim.GetAttribute(NAME)

    def test_unauthored(self):
        """Accept the fallback, which selects one solver."""
        self.assertFalse(self.attr.HasAuthoredValue())
        self.assertEqual(self.validate(self.prim), [])

    def test_one_solver(self):
        """Accept an authored sequence of one solver."""
        self.attr.Set(["jacobi"])
        self.assertEqual(self.validate(self.prim), [])

    def test_several_solvers(self):
        """Accept an authored sequence that warm-starts solvers from left to right."""
        self.attr.Set(["jacobi", "gauss-seidel"])
        self.assertEqual(self.validate(self.prim), [])

    def test_empty(self):
        """Report an authored empty sequence at the property."""
        self.attr.Set(Vt.TokenArray())
        self.assertEqual(len(self.attr.Get()), 0)
        self.assertEqual(self.validate(self.prim), [(ERROR, self.attr.GetPath())])

    def test_error_explains_correction(self):
        """Report an error with the affected property, prim, and requirement."""
        self.attr.Set(Vt.TokenArray())
        (finding,) = self.validator.Validate(self.prim)
        self.assertEqual(finding.GetType(), UsdValidation.ValidationErrorType.Error)
        self.assertEqual(finding.GetFixersByErrorName(), [])
        message = finding.GetMessage()
        for text in [NAME, "/Scene", "at least one", "auto"]:
            self.assertIn(text, message)

    def test_blocked(self):
        """Treat a blocked sequence as unauthored, as Newton does."""
        self.attr.Block()
        self.assertIsNone(self.attr.Get())
        self.assertEqual(self.validate(self.prim), [])

    def test_stronger_layer_empty(self):
        """Report an empty sequence that a stronger layer authors over a weaker layer's solvers."""
        weak = Sdf.Layer.CreateAnonymous()
        self.stage.GetRootLayer().subLayerPaths.append(weak.identifier)
        with Usd.EditContext(self.stage, weak):
            self.attr.Set(["jacobi"])
        self.attr.Set(Vt.TokenArray())
        self.assertEqual(self.validate(self.prim), [(ERROR, self.attr.GetPath())])

    def test_stronger_layer_solvers(self):
        """Accept solvers that a stronger layer authors over a weaker layer's empty sequence."""
        weak = Sdf.Layer.CreateAnonymous()
        self.stage.GetRootLayer().subLayerPaths.append(weak.identifier)
        with Usd.EditContext(self.stage, weak):
            self.attr.Set(Vt.TokenArray())
        self.attr.Set(["jacobi"])
        self.assertEqual(self.validate(self.prim), [])

    def test_without_schema(self):
        """Ignore an empty sequence on a prim without NewtonMPMSceneAPI."""
        prim = UsdPhysics.Scene.Define(self.stage, "/Other").GetPrim()
        prim.CreateAttribute(NAME, Sdf.ValueTypeNames.TokenArray, custom=True).Set(Vt.TokenArray())
        self.assertEqual(self.validate(prim), [])

    def test_other_solver_api(self):
        """Ignore the sequence of a prim that only has another solver's scene API."""
        prim = UsdPhysics.Scene.Define(self.stage, "/Xpbd").GetPrim()
        prim.ApplyAPI("NewtonXpbdSceneAPI")
        self.assertEqual(self.validate(prim), [])

    def test_keywords(self):
        """Select the validator through each of its keywords."""
        self.attr.Set(Vt.TokenArray())
        for keyword in ["NewtonMPM", "NewtonMPMSceneAPI", "NewtonValidators"]:
            with self.subTest(keyword=keyword):
                self.assertEqual(self.validate_with_keywords(keyword), [ERROR])


if __name__ == "__main__":
    unittest.main()
