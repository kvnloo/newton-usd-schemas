# SPDX-FileCopyrightText: Copyright (c) 2026 The Newton Developers
# SPDX-License-Identifier: Apache-2.0

from pxr import Usd

from ._registration import Finding, TimeRange, native_prim_task, register_prim_validator, validator_name

MPM_RHEOLOGY_SOLVERS_VALIDATOR = validator_name("MPMRheologySolversValidator")
RHEOLOGY_SOLVERS_EMPTY_ERROR = "MPMRheologySolversEmpty"


def check_mpm_rheology_solvers(prim: Usd.Prim, time_range: TimeRange) -> list[Finding]:
    if not prim.HasAPI("NewtonMPMSceneAPI"):
        return []
    attr = prim.GetAttribute("newton:mpm:rheologySolvers")
    # A blocked attribute resolves to None, and is unauthored to Newton, which then uses the fallback
    solvers = attr.Get(Usd.TimeCode.Default())
    if solvers is None or len(solvers) > 0:
        return []
    return [
        Finding(
            RHEOLOGY_SOLVERS_EMPTY_ERROR,
            attr,
            f"newton:mpm:rheologySolvers on <{prim.GetPath()}> is an empty array, but at least one solver must be provided. "
            'Author a sequence with at least one solver, such as ["auto"], or remove the opinion to use the fallback.',
        )
    ]


register_prim_validator("MPMRheologySolversValidator", native_prim_task(check_mpm_rheology_solvers))
