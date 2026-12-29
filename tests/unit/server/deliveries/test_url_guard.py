import socket
from collections.abc import Sequence
from ipaddress import ip_network

import pytest

from phoenix.server.deliveries.url_guard import (
    AllowedHost,
    BlockedUrlError,
    ResolveHost,
    check_url,
)

_PUBLIC_ADDRESS = "93.184.215.14"
_EVERY_ADDRESS: list[AllowedHost] = [ip_network("0.0.0.0/0"), ip_network("::/0")]


def _resolve_to(addresses: Sequence[str]) -> ResolveHost:
    async def resolve_host(*, host: str, port: int) -> Sequence[str]:
        return addresses

    return resolve_host


@pytest.mark.parametrize(
    "url, addresses, allowed_hosts",
    [
        pytest.param(
            "https://receiver.example.com/webhooks", [_PUBLIC_ADDRESS], [], id="public-https"
        ),
        pytest.param(
            "https://receiver.internal/webhooks",
            ["10.0.0.5"],
            ["receiver.internal"],
            id="listed-host-name",
        ),
        pytest.param(
            "https://receiver.internal/webhooks",
            ["10.0.0.5"],
            [ip_network("10.0.0.0/8")],
            id="listed-range",
        ),
        pytest.param(
            "https://10.0.0.5/webhooks",
            ["10.0.0.5"],
            [ip_network("10.0.0.5")],
            id="listed-address",
        ),
        pytest.param(
            "http://receiver.internal:8080/webhooks",
            ["10.0.0.5"],
            ["receiver.internal"],
            id="http-for-listed-host-name",
        ),
        pytest.param(
            "http://receiver.internal:8080/webhooks",
            ["10.0.0.5"],
            [ip_network("10.0.0.0/8")],
            id="http-for-listed-range",
        ),
        pytest.param(
            "https://[64:ff9b::5db8:d70e]/webhooks",
            ["64:ff9b::5db8:d70e"],
            [],
            id="nat64-address-of-public-ipv4-address",
        ),
        pytest.param(
            "http://[::1]:8080/webhooks",
            ["::1"],
            [ip_network("::1")],
            id="listed-ipv6-loopback-address",
        ),
    ],
)
async def test_public_and_listed_hosts_are_allowed(
    url: str, addresses: list[str], allowed_hosts: list[AllowedHost]
) -> None:
    checked_url = await check_url(
        url=url, allowed_hosts=allowed_hosts, resolve_host=_resolve_to(addresses)
    )
    assert str(checked_url.address) == addresses[0]


@pytest.mark.parametrize(
    "url, addresses, allowed_hosts",
    [
        pytest.param(
            "https://receiver.internal/webhooks",
            ["10.0.0.5"],
            ["other.internal"],
            id="private-address-of-unlisted-host",
        ),
        pytest.param(
            "https://receiver.internal/webhooks",
            ["10.0.0.5"],
            [ip_network("192.168.0.0/16")],
            id="private-address-outside-listed-range",
        ),
        pytest.param(
            "http://receiver.example.com/webhooks",
            [_PUBLIC_ADDRESS],
            [],
            id="http-for-public-host",
        ),
        pytest.param(
            "http://receiver.example.com/webhooks",
            [_PUBLIC_ADDRESS],
            ["other.example.com", ip_network("10.0.0.0/8")],
            id="http-for-unlisted-host",
        ),
        pytest.param(
            "ftp://receiver.example.com/webhooks",
            [_PUBLIC_ADDRESS],
            ["receiver.example.com"],
            id="other-scheme",
        ),
        pytest.param(
            "https://[64:ff9b::a00:1]/",
            ["64:ff9b::a00:1"],
            [],
            id="nat64-address-of-private-ipv4-address",
        ),
        pytest.param(
            "https://[64:ff9b::c0a8:101]/",
            ["64:ff9b::c0a8:101"],
            [],
            id="nat64-address-of-other-private-ipv4-address",
        ),
        pytest.param(
            "https://[64:ff9b::a9fe:a9fe]/latest/meta-data/",
            ["64:ff9b::a9fe:a9fe"],
            [],
            id="nat64-address-of-metadata-address",
        ),
        pytest.param(
            "https://[::a9fe:a9fe]/",
            ["::a9fe:a9fe"],
            [],
            id="ipv4-compatible-address-of-metadata-address",
        ),
    ],
)
async def test_unlisted_private_hosts_and_http_are_blocked(
    url: str, addresses: list[str], allowed_hosts: list[AllowedHost]
) -> None:
    with pytest.raises(BlockedUrlError):
        await check_url(url=url, allowed_hosts=allowed_hosts, resolve_host=_resolve_to(addresses))


@pytest.mark.parametrize(
    "url, addresses, allowed_hosts",
    [
        pytest.param(
            "http://metadata.google.internal/computeMetadata/v1/",
            ["169.254.169.254"],
            ["metadata.google.internal"],
            id="listed-name-of-metadata-address",
        ),
        pytest.param(
            "http://169.254.169.254/latest/meta-data/",
            ["169.254.169.254"],
            [ip_network("169.254.169.254")],
            id="listed-metadata-address",
        ),
        pytest.param(
            "http://receiver.internal/",
            ["169.254.169.254"],
            [ip_network("169.254.0.0/16")],
            id="metadata-address-in-listed-range",
        ),
        pytest.param(
            "http://[fd00:ec2::254]/",
            ["fd00:ec2::254"],
            [ip_network("fd00::/8")],
            id="ipv6-metadata-address",
        ),
        pytest.param(
            "http://100.100.100.200/",
            ["100.100.100.200"],
            [ip_network("100.64.0.0/10")],
            id="alibaba-metadata-address",
        ),
        pytest.param(
            "http://receiver.internal/",
            ["::ffff:169.254.169.254"],
            [ip_network("169.254.0.0/16")],
            id="ipv4-mapped-metadata-address",
        ),
        pytest.param(
            "http://receiver.internal/",
            ["64:ff9b::a9fe:a9fe"],
            [ip_network("::/0")],
            id="nat64-metadata-address",
        ),
        pytest.param(
            "http://receiver.internal/",
            ["64:ff9b:1::a9fe:a9fe"],
            [ip_network("::/0")],
            id="local-use-nat64-metadata-address",
        ),
        pytest.param(
            "http://receiver.internal/",
            ["::a9fe:a9fe"],
            [ip_network("::/0")],
            id="ipv4-compatible-metadata-address",
        ),
        pytest.param(
            "http://receiver.internal/",
            ["10.0.0.5", "169.254.169.254"],
            ["receiver.internal"],
            id="metadata-address-among-others",
        ),
        pytest.param(
            "http://169.254.170.2/v2/credentials",
            ["169.254.170.2"],
            _EVERY_ADDRESS,
            id="ecs-task-credentials-address",
        ),
        pytest.param(
            "http://169.254.170.23/v1/credentials",
            ["169.254.170.23"],
            _EVERY_ADDRESS,
            id="eks-pod-identity-address",
        ),
        pytest.param(
            "http://[fd00:ec2::23]/",
            ["fd00:ec2::23"],
            _EVERY_ADDRESS,
            id="eks-pod-identity-ipv6-address",
        ),
        pytest.param(
            "http://169.254.169.253/",
            ["169.254.169.253"],
            _EVERY_ADDRESS,
            id="aws-dns-address",
        ),
        pytest.param(
            "http://169.254.169.123/",
            ["169.254.169.123"],
            _EVERY_ADDRESS,
            id="aws-time-sync-address",
        ),
        pytest.param(
            "http://[fe80::1]/",
            ["fe80::1"],
            _EVERY_ADDRESS,
            id="ipv6-link-local-address",
        ),
        pytest.param(
            "http://receiver.internal/",
            ["169.254.170.2"],
            ["receiver.internal"],
            id="listed-name-of-credentials-address",
        ),
    ],
)
async def test_link_local_and_metadata_addresses_stay_blocked_when_listed(
    url: str, addresses: list[str], allowed_hosts: list[AllowedHost]
) -> None:
    with pytest.raises(BlockedUrlError, match="never allowed"):
        await check_url(url=url, allowed_hosts=allowed_hosts, resolve_host=_resolve_to(addresses))


@pytest.mark.parametrize(
    "host",
    [
        pytest.param(f"{'a' * 64}.example.com", id="label-of-64-characters"),
        pytest.param("receiver..example.com", id="empty-label"),
    ],
)
async def test_host_name_that_cannot_be_encoded_does_not_resolve(host: str) -> None:
    async def resolve_host(*, host: str, port: int) -> Sequence[str]:
        host.encode("idna")
        return [_PUBLIC_ADDRESS]

    with pytest.raises(socket.gaierror):
        await check_url(url=f"https://{host}/", allowed_hosts=[], resolve_host=resolve_host)
