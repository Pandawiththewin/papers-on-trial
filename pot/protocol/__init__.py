"""Freezing the rules (design spec, section 13): what is held, whether it still holds, and at which version.

Other code asks frozen_version(). It answers only after checking every frozen file.
"""

from pot.protocol.frozen import ProtocolError, frozen_version, protocol_problems

__all__ = ["ProtocolError", "frozen_version", "protocol_problems"]
