"""Operational tool contracts (docs/05-interfaces/TOOL_CONTRACTS.md).

Tools are narrow capabilities, never arbitrary command execution. This package
defines the *contracts* — typed, bounded input schemas and the allowlisted
catalogue. The tool gateway that executes tools against the simulated
environment (with authorization, approval binding, timeouts and audit) is built
in Roadmap Stages 1/3/4 on top of these contracts.
"""
