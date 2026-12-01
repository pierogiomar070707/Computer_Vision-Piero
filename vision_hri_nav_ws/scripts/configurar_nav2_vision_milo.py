"""Aplica el perfil angular de Visión a la configuración de simulación."""
from copy import deepcopy
import sys
from pathlib import Path

import yaml

base, profile, output = map(Path, sys.argv[1:])
nav = yaml.safe_load(base.read_text())
limits = yaml.safe_load(profile.read_text())
person_speed = limits.pop("max_rotational_vel_persona", limits["max_rotational_vel"])
if not 0 < limits["min_rotational_vel"] <= min(limits["max_rotational_vel"], person_speed):
    raise ValueError("La velocidad mínima debe ser positiva y no superar ninguna máxima.")
behaviors = nav["behavior_server"]["ros__parameters"]
behaviors.update(limits)
person = deepcopy(behaviors)
person.update(behavior_plugins=["spin_persona"], spin_persona=person.pop("spin"),
              max_rotational_vel=person_speed)
nav["behavior_server_persona"] = {"ros__parameters": person}
output.write_text(yaml.safe_dump(nav))
