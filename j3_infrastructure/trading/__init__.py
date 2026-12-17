"""Shared runtime support for trading executables."""

from .runtime_support import (
    build_runtime_config,
    print_trading_info,
    run_loop,
    run_single_cycle,
    setup_console_encoding,
    setup_logger,
)

__all__ = [
    "build_runtime_config",
    "print_trading_info",
    "run_loop",
    "run_single_cycle",
    "setup_console_encoding",
    "setup_logger",
]
