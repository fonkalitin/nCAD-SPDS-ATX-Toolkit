"""CAD MCP revision tokens must remain valid across gateway requests."""


def highlight_enabled(tool_name):
    # The legacy native highlight endpoint changes the CAD document revision.
    # Avoid it for the revision-aware CAD backend, including read-only requests.
    return not tool_name.startswith("cad__")
