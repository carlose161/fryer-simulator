"""Machine model registry.

To add a new machine:
  1. Create templates/<machine>.yaml with its signal map (machine.model: <name>).
  2. Create fryersim/models/<name>.py with a class derived from MachineModel.
  3. Register it here in MODELS.
  4. (Optional) add a synoptic in fryersim/gui and register it in SYNOPTICS.
"""
from .base import MachineModel
from .fryer import FryerModel

MODELS: dict[str, type[MachineModel]] = {
    "fryer": FryerModel,
}


def create_model(name: str, template) -> MachineModel:
    if name not in MODELS:
        raise KeyError(f"No model '{name}'. Available: {list(MODELS)}")
    return MODELS[name](template)
