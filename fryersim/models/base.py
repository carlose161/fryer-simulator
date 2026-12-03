"""Base class of a machine model (physical process + reference control)."""
from __future__ import annotations

from ..i18n import tr


class MachineModel:
    """A model has two independent parts:

    * process_step(): the machine physics (sensors). Computes the signals with
      owner = 'process' from the control outputs.
    * control_step(): a reference control program, equivalent to what the PLC
      should do. Only used in Simulation mode (virtual PLC).

    Both receive a {tag: engineering_value} dict and return the signals they change.
    """

    #: faults that can be injected from the console (description: i18n key "fault.<name>")
    FAULTS: tuple[str, ...] = ()
    #: adjustable process parameters (description: i18n key "param.<name>")
    PARAMS: tuple[str, ...] = ()

    def __init__(self, template):
        self.template = template
        self.faults: dict[str, bool] = {k: False for k in self.FAULTS}
        self.params: dict[str, float] = {}

    @staticmethod
    def fault_text(name: str) -> str:
        return tr(f"fault.{name}")

    @staticmethod
    def param_text(name: str) -> str:
        return tr(f"param.{name}")

    def initial_values(self) -> dict[str, float]:
        """Initial values (default setpoints, etc.)."""
        return {s.tag: s.default for s in self.template.signals if s.default is not None}

    def process_step(self, dt: float, v: dict[str, float]) -> dict[str, float]:
        raise NotImplementedError

    def control_step(self, dt: float, v: dict[str, float]) -> dict[str, float]:
        raise NotImplementedError

    def set_fault(self, name: str, active: bool):
        if name not in self.faults:
            raise KeyError(tr("cmd.unknown_fault", name=name, opts=", ".join(self.faults)))
        self.faults[name] = active

    def set_param(self, name: str, value: float):
        if name not in self.PARAMS:
            raise KeyError(tr("cmd.unknown_param", name=name, opts=", ".join(self.PARAMS)))
        self.params[name] = float(value)
