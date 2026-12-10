# SPDX-FileCopyrightText: Copyright (c) 2026 The Newton Developers
# SPDX-License-Identifier: Apache-2.0

import math

from pxr import Usd, UsdShade

from ._registration import Finding, TimeRange, native_prim_task, register_prim_validator, validator_name

MPM_MATERIAL_VALIDATOR = validator_name("MPMMaterialValidator")
ELASTIC_DAMPING_ERROR = "MPMElasticDampingWithoutYoungsModulus"
POINTS_MATERIAL_ERROR = "MPMPointsMaterialWithoutPhysicsMaterial"

POINTS_MATERIAL_APIS = ("NewtonMPMMaterialAPI", "PhysicsMaterialAPI", "PhysicsVolumeDeformableMaterialAPI")


def _get_default(attr: Usd.Attribute):
    """Return the value at the default time, or None when it is unauthored or blocked, as Newton treats both."""
    return attr.Get(Usd.TimeCode.Default())


def _applied_schemas(prim: Usd.Prim) -> list[str]:
    """Return the names of the applied schemas, including any that this OpenUSD does not register.

    `Usd.Prim.HasAPI` and `GetAppliedSchemas` omit schemas that are not registered, such as PhysicsVolumeDeformableMaterialAPI
    before OpenUSD adds it, and Newton's importer reads the names.
    """
    op = prim.GetMetadata("apiSchemas")
    return op.ApplyOperations([]) if op else []


def check_mpm_material(prim: Usd.Prim, time_range: TimeRange) -> list[Finding]:
    if prim.HasAPI("NewtonMPMMaterialAPI"):
        return _check_elastic_damping(prim)
    if prim.HasAPI("NewtonPointsDeformableSimAPI"):
        return _check_points_material(prim)
    return []


def _check_elastic_damping(prim: Usd.Prim) -> list[Finding]:
    damping = _get_default(prim.GetAttribute("newton:mpm:elasticDamping"))
    youngs_attr = prim.GetAttribute("newton:mpm:youngsModulus")
    youngs = _get_default(youngs_attr)
    # -inf selects the engine's positive default
    if not damping or youngs is None or youngs == -math.inf or (math.isfinite(youngs) and youngs > 0):
        return []
    return [
        Finding(
            ELASTIC_DAMPING_ERROR,
            youngs_attr,
            f"newton:mpm:youngsModulus on <{prim.GetPath()}> is {youngs!r}, but newton:mpm:elasticDamping is {damping!r}. "
            "A non-zero newton:mpm:elasticDamping requires a finite positive newton:mpm:youngsModulus, "
            "or -inf to select the engine's default. Author a finite positive Young's modulus, or set the damping to 0.",
        )
    ]


def _check_points_material(prim: Usd.Prim) -> list[Finding]:
    material, binding = UsdShade.MaterialBindingAPI(prim).ComputeBoundMaterial("physics")
    if not material or set(POINTS_MATERIAL_APIS).intersection(_applied_schemas(material.GetPrim())):
        return []
    return [
        Finding(
            POINTS_MATERIAL_ERROR,
            binding,
            f"<{prim.GetPath()}> has NewtonPointsDeformableSimAPI and is bound with the physics purpose to <{material.GetPath()}>, "
            f"which applies none of {', '.join(POINTS_MATERIAL_APIS)}. Apply one of them to the material, or bind another material.",
        )
    ]


register_prim_validator("MPMMaterialValidator", native_prim_task(check_mpm_material))
