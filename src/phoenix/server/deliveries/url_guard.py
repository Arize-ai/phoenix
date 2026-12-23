"""Decides where webhooks may send."""

import socket
from asyncio import get_running_loop
from collections.abc import Sequence
from dataclasses import dataclass
from ipaddress import IPv4Address, IPv4Network, IPv6Address, IPv6Network, ip_address
from typing import Protocol, Union

import httpx2

_IPAddress = Union[IPv4Address, IPv6Address]
AllowedHost = Union[str, IPv4Network, IPv6Network]
"""A host name, or the network of an IP address or CIDR range, from
PHOENIX_WEBHOOKS_ALLOWED_HOSTS."""

_METADATA_ADDRESSES = frozenset(
    ip_address(address) for address in ("169.254.169.254", "fd00:ec2::254", "100.100.100.200")
)
_DEFAULT_PORTS = {"https": 443, "http": 80}


class ResolveHost(Protocol):
    async def __call__(self, *, host: str, port: int) -> Sequence[str]: ...


async def resolve_host(*, host: str, port: int) -> Sequence[str]:
    address_infos = await get_running_loop().getaddrinfo(host, port, type=socket.SOCK_STREAM)
    return [str(address_info[4][0]) for address_info in address_infos]


class BlockedUrlError(Exception):
    """Phoenix does not send to the URL."""


@dataclass(frozen=True)
class CheckedUrl:
    url: httpx2.URL
    address: _IPAddress
    """The address the URL's host resolved to, which the request must connect to."""


async def check_url(
    *,
    url: str,
    allowed_hosts: Sequence[AllowedHost],
    resolve_host: ResolveHost = resolve_host,
) -> CheckedUrl:
    """Resolves the URL's host once and returns the address to connect to, when Phoenix may
    send to the URL.

    Raises BlockedUrlError when Phoenix may not send to the URL, and socket.gaierror when its
    host does not resolve.
    """
    try:
        parsed_url = httpx2.URL(url)
    except httpx2.InvalidURL as error:
        raise BlockedUrlError("The URL is not valid.") from error
    if parsed_url.scheme not in _DEFAULT_PORTS or not parsed_url.raw_host:
        raise BlockedUrlError("The URL must start with https://.")
    host = parsed_url.raw_host.decode("ascii")
    port = parsed_url.port or _DEFAULT_PORTS[parsed_url.scheme]
    addresses = [ip_address(address) for address in await resolve_host(host=host, port=port)]
    host_is_listed = host.lower().rstrip(".") in allowed_hosts
    if not addresses or not all(
        _may_send_to(address, host_is_listed=host_is_listed, allowed_hosts=allowed_hosts)
        for address in addresses
    ):
        raise BlockedUrlError("The URL's host resolves to a private or reserved address.")
    if parsed_url.scheme == "http" and not (
        host_is_listed or all(_is_listed(address, allowed_hosts) for address in addresses)
    ):
        raise BlockedUrlError("The URL must start with https://.")
    return CheckedUrl(url=parsed_url, address=addresses[0])


def _may_send_to(
    address: _IPAddress, *, host_is_listed: bool, allowed_hosts: Sequence[AllowedHost]
) -> bool:
    if _unmapped(address) in _METADATA_ADDRESSES:
        return False
    is_public = address.is_global and not address.is_multicast
    return is_public or host_is_listed or _is_listed(address, allowed_hosts)


def _is_listed(address: _IPAddress, allowed_hosts: Sequence[AllowedHost]) -> bool:
    return any(
        _unmapped(address) in allowed_host
        for allowed_host in allowed_hosts
        if not isinstance(allowed_host, str)
    )


def _unmapped(address: _IPAddress) -> _IPAddress:
    if isinstance(address, IPv6Address) and address.ipv4_mapped is not None:
        return address.ipv4_mapped
    return address
