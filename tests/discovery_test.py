"""Tests for the UDP discovery responses."""

from collections import OrderedDict
from unittest.mock import Mock

import pytest

from aioslimproto.discovery import DiscoveryProtocol

_ADDR = ("192.168.1.20", 3483)


def _protocol(name: str) -> DiscoveryProtocol:
    """Create a discovery protocol with a mocked transport."""
    protocol = DiscoveryProtocol("192.168.1.10", 3483, 9090, 9000, name, "abc")
    protocol.transport = Mock()
    return protocol


def _tlvs(dgram: bytes) -> dict[str, bytes]:
    """Read the TLVs of a response the way a player does: the length counts bytes."""
    assert dgram.startswith(b"E")
    result, idx = {}, 1
    while idx < len(dgram):
        key, length = dgram[idx : idx + 4].decode(), dgram[idx + 4]
        result[key] = dgram[idx + 5 : idx + 5 + length]
        idx += 5 + length
    return result


class TestTlvDiscoveryResponse:
    """Each TLV length byte is the byte length of the value that follows."""

    @pytest.mark.parametrize("name", ["Music Assistant", "Küche", "x" * 200, "ü" * 200])
    def test_every_field_after_the_name_is_read_back(self, name: str) -> None:
        """A long or non-ASCII server name does not shift the fields after it."""
        protocol = _protocol(name)
        request = OrderedDict([("NAME", None), ("JSON", None), ("UUID", None)])

        protocol.send_tlv_discovery_response(
            protocol.build_tlv_response(request), _ADDR
        )

        fields = _tlvs(protocol.transport.sendto.call_args.args[0])
        assert fields["NAME"].decode() == name.encode()[:255].decode(errors="ignore")
        assert fields["JSON"] == b"9000"
        assert fields["UUID"] == b"abc"

    def test_an_unknown_field_is_sent_empty(self) -> None:
        """A requested field the server has no value for gets length 0."""
        protocol = _protocol("MA")

        protocol.send_tlv_discovery_response(OrderedDict([("XXXX", None)]), _ADDR)

        assert protocol.transport.sendto.call_args.args[0] == b"EXXXX\x00"
