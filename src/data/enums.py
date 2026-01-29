from enum import IntEnum

## Enum definitions

# Legacy enum for fixed encoder types:
# class EncoderType(IntEnum):
#     LOW_ENERGY = 0
#     HIGH_ENERGY = 1

class NetworkType(IntEnum):
    FIXED_NETWORK = 0
    MOBILE_NETWORK = 1

# TODO #16: See if there's any use for this enum
# Enum might be made configurable through the Enum functional API:
# https://docs.python.org/3/howto/enum.html#functional-api
# class UserTerminalType(IntEnum):
#     SMARTPHONE = 0
#     TABLET = 1
#     LAPTOP = 2
#     TV = 3
#     DESKTOP_PC = 4

class EnergyOrigin(IntEnum):
    USER_TERMINAL = 0
    VIDEO_PROVIDER = 1
    NETWORK = 2