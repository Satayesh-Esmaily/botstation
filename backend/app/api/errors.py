"""Error responses."""
from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


async def validation_error_handler(_request: Request, error: RequestValidationError) -> JSONResponse:
    """FastAPI's default 422 answer repeats the submitted value under "input". For a password
    field that would send the password back and leave it in logs and browser tools. This handler
    keeps only where the problem is and what it is."""
    problems = [
        {
            "loc": list(item["loc"]),
            "msg": str(item["msg"]).removeprefix("Value error, "),
            "type": item["type"],
        }
        for item in error.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": problems})