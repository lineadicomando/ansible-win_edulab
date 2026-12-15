import re
from pathlib import Path
import yaml

PROJECT_ROOT = Path(__file__).parent.parent

_INVENTORY_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")


def validate_inventory(inventory) -> str | None:
    """Return an error message if inventory is not a usable inventory name, else None.

    An inventory is a directory directly under inventories/ holding hosts.yaml,
    named by its directory name alone: a name with a separator or '..' would
    reach files outside it, and a missing one used to run anyway, ending with
    "no hosts matched" and exit code 0, which reads as success.
    """
    available = ", ".join(list_inventories()) or "none"
    if not isinstance(inventory, str) or not _INVENTORY_NAME.match(inventory) or ".." in inventory:
        return f"invalid inventory name {inventory!r}. Available: {available}"
    if not (PROJECT_ROOT / "inventories" / inventory / "hosts.yaml").is_file():
        return f"Inventory {inventory!r} not found. Available: {available}"
    return None


def load_inventory(inventory: str = "school") -> dict:
    error = validate_inventory(inventory)
    if error:
        raise FileNotFoundError(error)
    path = PROJECT_ROOT / "inventories" / inventory / "hosts.yaml"
    with open(path) as f:
        raw = yaml.safe_load(f)
    return _parse(raw)


def list_inventories() -> list[str]:
    return sorted(p.name for p in (PROJECT_ROOT / "inventories").iterdir() if (p / "hosts.yaml").is_file())


def _parse(raw: dict) -> dict:
    hosts: dict = {}
    direct: dict = {}
    children: dict = {}
    _walk(raw.get("all", {}), hosts, direct, children)
    groups = {name: _members(name, direct, children) for name in direct}
    return {"hosts": hosts, "groups": groups}


def _walk(node: dict, hosts: dict, direct: dict, children: dict, group_name: str = None):
    if group_name:
        direct.setdefault(group_name, [])
        children.setdefault(group_name, [])

    for host, vars_ in (node.get("hosts") or {}).items():
        if host not in hosts:
            hosts[host] = vars_ or {}
        if group_name and host not in direct[group_name]:
            direct[group_name].append(host)

    for child_name, child_node in (node.get("children") or {}).items():
        if group_name and child_name not in children[group_name]:
            children[group_name].append(child_name)
        _walk(child_node or {}, hosts, direct, children, child_name)


def _members(name: str, direct: dict, children: dict, seen: set = None) -> list[str]:
    """A group's hosts, its own first and then those of its child groups.

    A group may be made of children alone, and a child is often just a name
    that points at a group defined elsewhere in the file.
    """
    seen = seen if seen is not None else set()
    if name in seen:
        return []
    seen.add(name)
    members = list(direct.get(name, []))
    for child in children.get(name, []):
        for host in _members(child, direct, children, seen):
            if host not in members:
                members.append(host)
    return members
