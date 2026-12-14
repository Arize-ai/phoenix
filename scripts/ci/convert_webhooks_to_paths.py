"""Rewrite an OpenAPI schema's webhooks as paths that return their payloads.

A webhook payload is a request that Phoenix sends, so the compatibility rules for responses
apply to it: removing a field breaks receivers, and adding one does not. openapi-diff applies
the rules for requests to webhooks. This script moves each webhook payload into the response
of a path so that openapi-diff checks it with the response rules.

Only the standard library is used, so CI can run this on a checkout without dependencies.
"""

import json
from argparse import ArgumentParser
from typing import Any


def convert_webhooks_to_paths(openapi_schema: dict[str, Any]) -> dict[str, Any]:
    """Return a schema whose only paths are ``/webhooks/{name}``, each returning the payload."""
    paths: dict[str, Any] = {}
    for webhook_name, operations in openapi_schema.get("webhooks", {}).items():
        operation = operations["post"]
        paths[f"/webhooks/{webhook_name}"] = {
            "get": {
                "operationId": operation["operationId"],
                "responses": {
                    "200": {
                        "description": "The webhook payload.",
                        "content": operation["requestBody"]["content"],
                    }
                },
            }
        }
    return {
        "openapi": openapi_schema["openapi"],
        "info": openapi_schema["info"],
        "paths": paths,
        "components": openapi_schema.get("components", {}),
    }


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("input", help="Path to the OpenAPI schema to read")
    parser.add_argument("output", help="Path to write the converted schema to")
    args = parser.parse_args()
    with open(args.input) as input_file:
        schema = json.load(input_file)
    with open(args.output, "w") as output_file:
        json.dump(convert_webhooks_to_paths(schema), output_file, indent=2)
