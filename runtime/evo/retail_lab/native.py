"""Dedicated single-process import path for the provider-free qualification."""

import sys
import types


def offline(*a, **kw):
    raise RuntimeError("No transport configured")


if "litellm" not in sys.modules:
    shim = types.ModuleType("litellm")
    shim.completion = offline
    sys.modules["litellm"] = shim
from evo_harness import tau_bench as evo
from tau_bench.agents import tool_calling_agent as solver
from tau_bench.envs import user, base
from tau_bench.envs.retail.rules import RULES
from tau_bench.envs.retail.wiki import WIKI
from tau_bench.envs.retail.tools import ALL_TOOLS
from tau_bench.envs.retail.tasks_test import TASKS_TEST
