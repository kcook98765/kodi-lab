"""Owner grants and exact managed native credential application."""

from __future__ import annotations

import json
import re
import time
from hashlib import sha256
from typing import TYPE_CHECKING
from uuid import uuid4

from .credential_vault import (
    ADMIN_DESTINATION_OPERATIONS,
    ADMIN_OPERATIONS,
    DESTINATION,
    DESTINATIONS,
    Vault,
    code_fingerprint,
    native_setting,
    same_value,
    timestamp,
)
from .protocol import Document, OperationReply, Refusal, actor_key
from .runtime import atomic

if TYPE_CHECKING:
    from .controller import Controller


def request(
    controller: Controller, actor: str, operation: str, arguments: object
) -> OperationReply:
    started = time.monotonic()
    if not isinstance(arguments, dict):
        raise Refusal("invalid_arguments")
    args = arguments.copy()
    if operation in ADMIN_OPERATIONS:
        if actor != "admin":
            raise Refusal("credential_admin_required")
        if operation in ADMIN_DESTINATION_OPERATIONS:
            args.setdefault("setting", DESTINATION[1])
        required = set(ADMIN_OPERATIONS[operation])
    else:
        if actor == "admin":
            raise Refusal("credential_client_required")
        required = {"credential", "authority"}
        if operation == "managed_credential_apply":
            required |= {"alias", "addon", "setting"}
        args.setdefault("generation", "omega")
        required.add("generation")
    if set(args) != required or any(
        not isinstance(field, str) or len(field) > 256 for field in args.values()
    ):
        raise Refusal("invalid_arguments")
    if "credential" in args and actor_key(args["credential"]) == "admin":
        raise Refusal("credential_client_required")
    if "client" in args and actor_key(args["client"]) == "admin":
        raise Refusal("credential_client_required")
    if args.get("mode", "once") not in {"once", "reusable"}:
        raise Refusal("invalid_arguments")
    if "generation" in args and args["generation"] not in controller.runtimes:
        raise Refusal("managed_generation_unavailable")
    generation = args.pop("generation", "omega")
    try:
        with controller.omega.exclusive():
            controller.runtime = controller.runtimes[generation]
            controller.actor = actor
            try:
                result = dispatch_locked(controller, actor, operation, args)
            finally:
                controller.runtime = controller.omega
                controller.actor = "admin"
    except Refusal:
        raise
    except Exception:
        # Never propagate exception messages from a boundary that handled a value.
        raise Refusal("credential_operation_unconfirmed") from None
    return {"result": result, "elapsed_seconds": round(time.monotonic() - started, 3)}


def dispatch_locked(
    ctl: Controller, actor: str, operation: str, args: dict[str, str]
) -> Document:
    vault = Vault(ctl.omega.root)
    doc = vault.load()
    if operation == "vault_view":
        return vault.view(doc)
    if operation in {"vault_add", "vault_replace", "vault_delete"}:
        return vault.edit(doc, operation, args)
    if operation == "vault_revoke_all":
        doc["grants"].clear()
        doc["reviews"].clear()
        vault.audit(doc, actor, "revoke_all", "complete")
        return {"state": "complete"}
    if operation == "vault_revoke":
        grant = doc["grants"].pop(args["grant"], None)
        if grant is None:
            raise Refusal("credential_grant_missing")
        vault.audit(doc, actor, "revoke", "complete", grant["alias"], grant)
        return {"state": "complete"}
    if operation in {"vault_review", "vault_grant"}:
        alias = args["alias"]
        entry = vault.entry(doc, alias)
        destination = (DESTINATION[0], args["setting"])
        provider = DESTINATIONS.get(destination)
        if provider is None:
            raise Refusal("credential_setting_unsupported")
        # Earlier vaults let administrators choose any service label for OMDb.
        # Keep those entries usable and reserve explicitly labelled TMDb entries
        # for the new destination.
        tmdb_service = entry["service"].strip().casefold() == "tmdb"
        if tmdb_service != (provider == "TMDb"):
            raise Refusal("credential_provider_mismatch")
        scope = {
            **binding(ctl, destination),
            "alias": alias,
            "client": args["client"],
            "credential": args["credential"],
            "authority": args["authority"],
            "mode": args["mode"],
        }
        proof = sha256(
            json.dumps([scope, entry["revision"]], sort_keys=True).encode()
        ).hexdigest()
        now = time.time()
        reviews = {
            key: item for key, item in doc["reviews"].items() if item["until"] > now
        }
        doc["reviews"] = reviews
        if operation == "vault_review":
            if len(reviews) >= 32:
                raise Refusal("credential_vault_capacity")
            review = uuid4().hex
            reviews[review] = {"proof": proof, "until": now + 300}
            vault.save(doc)
            return {**scope, "review": review}
        confirmation = reviews.pop(args["review"], None)
        if confirmation is None or confirmation["proof"] != proof:
            raise Refusal("credential_review_stale")
        if len(doc["grants"]) >= 128:
            raise Refusal("credential_vault_capacity")
        grant_id = uuid4().hex
        grant = {**scope, "id": grant_id, "created": timestamp()}
        doc["grants"][grant_id] = grant
        vault.audit(doc, actor, "grant", "complete", alias, grant)
        return {"state": "complete"}
    if operation == "vault_clear_native":
        native_destination = binding(ctl, (DESTINATION[0], args["setting"]))
        require_mutation(ctl)
        return apply_native(ctl, vault, doc, "clear_native", "", native_destination, "")
    return agent(ctl, vault, doc, actor, operation, args)


def binding(ctl: Controller, destination: tuple[str, str]) -> Document:
    runtime = ctl.runtime
    if destination not in DESTINATIONS:
        raise Refusal("credential_setting_unsupported")
    addon, setting = destination
    if ctl.omega.public.session.exists():
        raise Refusal("credential_public_test_refused")
    if not runtime.ready():
        raise Refusal("credential_runtime_not_ready")
    row = ctl.installed(addon)
    if not row or not row.get("enabled"):
        raise Refusal("credential_consumer_unavailable")
    slot = runtime.read_pointer()
    return {
        "generation": runtime.generation,
        "target": str(runtime.target),
        "profile": slot,
        "image": runtime.image,
        "addon": addon,
        "setting": setting,
        "addon_version": row["version"],
        "code": code_fingerprint(runtime.profile(slot), addon, setting),
    }


def require_mutation(ctl: Controller) -> None:
    previous = ctl.last_operation()
    if previous and previous["state"] == "pending":
        raise Refusal("managed_recovery_required")
    # Reuse the ordinary managed settings ownership and human-input rules.
    ctl.authorize_profile("addon_setting", ctl.actor, None)


def approved(grant: Document, identity: Document) -> bool:
    return all(grant.get(key) == value for key, value in identity.items())


def agent(
    ctl: Controller,
    vault: Vault,
    doc: Document,
    actor: str,
    operation: str,
    args: dict[str, str],
) -> Document:
    matching = {
        key: grant
        for key, grant in doc["grants"].items()
        if approved(
            grant,
            {
                "client": actor,
                "credential": args["credential"],
                "authority": args["authority"],
                "generation": ctl.runtime.generation,
            },
        )
    }
    if operation == "managed_credential_list":
        fields = ("alias", "generation", "addon", "setting", "addon_version", "mode")
        destinations: dict[tuple[str, str], Document | None] = {}
        credentials = []
        for grant in matching.values():
            route = (grant["addon"], grant["setting"])
            if route not in destinations:
                try:
                    destinations[route] = binding(ctl, route)
                except Refusal:
                    destinations[route] = None
            bound = destinations[route]
            if bound is not None and approved(grant, bound):
                credentials.append(
                    {
                        **{key: grant[key] for key in fields},
                        "service": vault.entry(doc, grant["alias"])["service"],
                    }
                )
        return {"credentials": credentials}
    alias = args["alias"]
    route = (args["addon"], args["setting"])
    audited_route = route if route in DESTINATIONS else DESTINATION
    destination = {
        "generation": ctl.runtime.generation,
        "target": str(ctl.runtime.target),
        "addon": audited_route[0],
        "setting": audited_route[1],
    }
    audit_alias = alias if alias in doc["entries"] else ""
    try:
        if route not in DESTINATIONS:
            raise Refusal("credential_setting_unsupported")
        candidates = [
            key
            for key, grant in matching.items()
            if grant["alias"] == alias and (grant["addon"], grant["setting"]) == route
        ]
        if not candidates:
            raise Refusal("credential_not_authorized")
        entry = vault.entry(doc, alias)
        destination = binding(ctl, route)
        candidates = [key for key in candidates if approved(matching[key], destination)]
        if not candidates:
            raise Refusal("credential_grant_stale")
        require_mutation(ctl)
    except Refusal as error:
        safe_failure = str(error)
        if not re.fullmatch(r"[a-z_]{1,64}", safe_failure):
            safe_failure = "credential_operation_unconfirmed"
        vault.audit(doc, actor, "apply", safe_failure, audit_alias, destination)
        raise Refusal(safe_failure) from None
    grant_id = min(candidates, key=lambda key: matching[key]["mode"] != "once")
    if matching[grant_id]["mode"] == "once":
        del doc["grants"][grant_id]
    return apply_native(ctl, vault, doc, "apply", alias, destination, entry["secret"])


def apply_native(
    ctl: Controller,
    vault: Vault,
    doc: Document,
    operation: str,
    alias: str,
    destination: Document,
    secret: str,
) -> Document:
    profile = ctl.runtime.profile(destination["profile"])
    # Keep raw log export suppressed even after a subsequent clear or replacement.
    atomic(profile / ".kodi-lab-sensitive-settings", b"1\n")
    vault.audit(doc, ctl.actor, operation, "started", alias, destination)
    addon, setting = destination["addon"], destination["setting"]
    result = "credential_native_write_unconfirmed"
    try:
        reply = ctl.runtime.signed(
            "managed_v2_setting", {"addon": addon, "key": setting, "value": secret}
        )
        if reply == {"state": "verified"} and same_value(
            native_setting(profile, addon, setting), secret
        ):
            result = "verified"
    except Exception:
        pass
    vault.audit(doc, ctl.actor, operation, result, alias, destination)
    if result != "verified":
        raise Refusal(result)
    return {
        "state": "verified",
        "addon": addon,
        "setting": setting,
        "generation": destination["generation"],
    }
