"""The whole backend is tested without the internet."""

import socket

import httpx
import pytest


async def test_a_name_is_not_even_looked_up() -> None:
    async with httpx.AsyncClient() as client:
        with pytest.raises(RuntimeError, match=r"A test tried to reach api\.groq\.com"):
            await client.get("https://api.groq.com/openai/v1/models")


def test_an_address_is_not_called() -> None:
    with socket.socket() as plain, pytest.raises(RuntimeError, match=r"A test tried to reach 192\.0\.2\.1"):
        plain.connect(("192.0.2.1", 80))
