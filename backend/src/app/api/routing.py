from collections.abc import Callable, Iterable
from typing import Any

from fastapi import APIRouter


def route_methods(
    router: APIRouter, path: str, methods: Iterable[str], **kwargs: Any
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        for method in methods:
            suffix = method.lower()
            router.add_api_route(
                path,
                func,
                methods=[method],
                name=f"{func.__name__}_{suffix}",
                operation_id=f"{func.__name__}_{suffix}",
                **kwargs,
            )
        return func

    return decorator
