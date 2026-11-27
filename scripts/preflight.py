"""Compare a frozen evaluation contract and optional checkpoint using only local JSON."""

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import sys


PINS = ("experiment", "baseline", "evaluator", "fixtures", "environment")
PHASES = ("declared", "baseline", "build", "evaluate", "review", "closed")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate JSON object key")
        result[key] = value
    return result


def reject_constant(_value):
    raise ValueError("non-finite JSON number")


def load(path, label):
    try:
        raw = path.read_bytes()
        value = json.loads(raw, object_pairs_hook=unique_object, parse_constant=reject_constant)
    except (OSError, ValueError, RecursionError):
        raise ValueError(f"{label} must be a readable, unambiguous JSON object") from None
    require(isinstance(value, dict), f"{label} must be a JSON object")
    return raw, value


def is_text(value):
    return isinstance(value, str) and bool(value.strip())


def is_text_list(value):
    return isinstance(value, list) and all(is_text(item) for item in value)


def validate_contract(contract):
    for field in (*PINS, "goal"):
        require(is_text(contract.get(field)), f"contract.{field} must be nonempty text")
    for field in ("scope", "gates"):
        items = contract.get(field)
        require(is_text_list(items) and items, f"contract.{field} must list entries")
    require("holdout" in contract, "contract.holdout must be declared")
    holdout = contract["holdout"]
    require(holdout is None or is_text(holdout), "contract.holdout must be text or null")

    metric = contract.get("metric")
    require(isinstance(metric, dict), "contract.metric must be an object")
    require(is_text(metric.get("name")) and is_text(metric.get("threshold")),
            "contract.metric needs a name and threshold")
    require(metric.get("direction") in ("lower", "higher", "pass"),
            "contract.metric.direction must be lower, higher, or pass")
    budget = contract.get("budget_s")
    require(type(budget) is int and budget > 0, "contract.budget_s must be a positive integer")

    commands = contract.get("commands")
    require(isinstance(commands, list) and commands, "contract.commands must list checks")
    command_ids = set()
    has_full = False
    for index, command in enumerate(commands):
        label = f"contract.commands[{index}]"
        require(isinstance(command, dict), f"{label} must be an object")
        check_id = command.get("id")
        require(is_text(check_id) and check_id not in command_ids, f"{label} needs a unique ID")
        command_ids.add(check_id)
        stage = command.get("stage")
        require(stage in ("smoke", "full"), f"{label}.stage must be smoke or full")
        has_full = has_full or stage == "full"
        argv = command.get("argv")
        require(isinstance(argv, list) and argv and is_text(argv[0])
                and all(isinstance(arg, str) and "\0" not in arg for arg in argv),
                f"{label}.argv needs an executable and string arguments")
        cwd = command.get("cwd")
        require(is_text(cwd) and not PurePosixPath(cwd).is_absolute()
                and ".." not in PurePosixPath(cwd).parts and "\0" not in cwd,
                f"{label}.cwd must be relative to the checkout")
        timeout = command.get("timeout_s")
        require(type(timeout) is int and 0 < timeout <= budget,
                f"{label}.timeout_s must be positive and within the declared budget")
    require(has_full, "contract.commands must include a full check")


def validate_checkpoint(checkpoint, contract, digest):
    require(checkpoint.get("contract_sha256") == digest, "checkpoint contract digest mismatch")
    for field in PINS:
        require(checkpoint.get(field) == contract[field], f"checkpoint {field} mismatch")
    for field in ("owner", "next"):
        require(is_text(checkpoint.get(field)), f"checkpoint.{field} must be nonempty text")
    phase = checkpoint.get("phase")
    require(phase in PHASES, "checkpoint.phase is unknown")
    for field in ("candidate", "pending_decision", "approval"):
        require(field in checkpoint, f"checkpoint.{field} must be declared")
        require(checkpoint[field] is None or is_text(checkpoint[field]),
                f"checkpoint.{field} must be text or null")
    require(phase not in ("evaluate", "review") or checkpoint["candidate"] is not None,
            "checkpoint needs a candidate revision to evaluate or review")
    require(is_text_list(checkpoint.get("evidence_events")), "checkpoint.evidence_events must be a list of IDs")
    remaining = checkpoint.get("remaining_s")
    require(type(remaining) is int and 0 <= remaining <= contract["budget_s"],
            "checkpoint.remaining_s must be within the declared budget")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("contract", type=Path)
    parser.add_argument("checkpoint", type=Path, nargs="?")
    args = parser.parse_args()
    try:
        raw, contract = load(args.contract, "contract")
        validate_contract(contract)
        digest = hashlib.sha256(raw).hexdigest()
        if args.checkpoint is not None:
            _, checkpoint = load(args.checkpoint, "checkpoint")
            validate_checkpoint(checkpoint, contract, digest)
    except ValueError as error:
        print(f"preflight: {error}", file=sys.stderr)
        return 1
    print(digest)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
