"""OpenAPI extensions for routes FastAPI does not document."""

import inspect
from typing import Any

from fastapi import FastAPI
from fastapi.dependencies.utils import get_flat_params
from fastapi.params import ParamTypes
from fastapi.routing import APIWebSocketRoute

_WS_HANDSHAKE_NOTE = (
    "\n\nUse the WebSocket protocol (`ws://` or `wss://`), not HTTP GET. "
    "Send ``Authorization: Bearer <jwt>`` on the handshake. "
    "The server emits JSON text frames until it closes with code ``1000``, or "
    "``4401`` (unauthorized) / ``4404`` (unknown review or not owner)."
)


def install_websocket_openapi(application: FastAPI) -> None:
    """
    Wrap ``application.openapi`` so WebSocket routes appear in Swagger.

    :param application: FastAPI instance with ``APIWebSocketRoute`` entries
    """
    original_openapi = application.openapi

    def openapi() -> dict[str, Any]:
        schema = original_openapi()
        merge_websocket_paths(schema, application.routes)
        return schema

    application.openapi = openapi  # type: ignore[method-assign]


def merge_websocket_paths(
    schema: dict[str, Any],
    routes: list[Any],
) -> None:
    """
    Document each ``APIWebSocketRoute`` as an OpenAPI ``get`` handshake.

    :param schema: OpenAPI document to update in place
    :param routes: FastAPI route list from ``application.routes``
    """
    paths = schema.setdefault("paths", {})
    for route in routes:
        if not isinstance(route, APIWebSocketRoute):
            continue
        path_item = paths.setdefault(route.path_format, {})
        existing = path_item.get("get")
        if isinstance(existing, dict) and existing.get("x-websocket"):
            continue
        path_item["get"] = websocket_path_operation(route)


def websocket_path_operation(route: APIWebSocketRoute) -> dict[str, Any]:
    """
    Build the OpenAPI path operation for one WebSocket route.

    :param route: registered WebSocket route

    :return: operation object for the path item ``get`` key
    """
    description = inspect.cleandoc(route.endpoint.__doc__ or "")
    description = f"{description}{_WS_HANDSHAKE_NOTE}"
    parameters = [
        _parameter_openapi(field)
        for field in get_flat_params(route.dependant)
        if field.field_info.in_ is ParamTypes.path
    ]
    path_slug = route.path_format.strip("/").replace("/", "_")
    path_slug = path_slug.replace("{", "").replace("}", "")
    operation_id = f"{route.name}_{path_slug}_get"
    return {
        "summary": route.name.replace("_", " ").title(),
        "description": description,
        "operationId": operation_id,
        "parameters": parameters,
        "responses": {
            "101": {
                "description": "Switching Protocols to WebSocket",
            },
        },
        "x-websocket": True,
    }


def _parameter_openapi(field: Any) -> dict[str, Any]:
    """
    Map one path param field to an OpenAPI parameter object.

    :param field: FastAPI model field from ``get_flat_params``

    :return: OpenAPI parameter dict
    """
    schema: dict[str, Any] = {"type": "string"}
    return {
        "name": field.alias,
        "in": "path",
        "required": True,
        "schema": schema,
    }