from enum import Enum


class MaskType(str, Enum):
    CYTOPLASM = "Cytoplasm"
    NUCLEI = "Nuclei"
    SPOT = "Spot"
    CUSTOM = "CUSTOM"


cytoplasm_id_prefix = "C"
nuclei_id_prefix = "N"
spot_id_prefix = "S"


def get_element_id(prefix: str, series: int, channel: int, mask_id: int) -> str:
    return f"{prefix}-{series}-{channel}-{mask_id}"


def get_cytoplasm_id(series: int, channel: int, mask_id: int) -> str:
    return get_element_id(cytoplasm_id_prefix, series, channel, mask_id)


def get_nuclei_id(series: int, channel: int, mask_id: int) -> str:
    return get_element_id(nuclei_id_prefix, series, channel, mask_id)


def get_spot_id(series: int, channel: int, mask_id: int) -> str:
    return get_element_id(spot_id_prefix, series, channel, mask_id)


def identify_element_and_get_id(series: int, channel: int, mask_id: int, mask_type=None):
    if isinstance(mask_type, MaskType):
        match mask_type:
            case MaskType.CYTOPLASM:
                return get_cytoplasm_id(series, channel, mask_id)
            case MaskType.NUCLEI:
                return get_nuclei_id(series, channel, mask_id)
            case MaskType.SPOT:
                return get_spot_id(series, channel, mask_id)
            case _:
                raise ValueError("Unknown mask type")
                # return get_element_id("UNKNOWN", series, channel, mask_id)

    elif isinstance(mask_type, str):
        return get_element_id(mask_type[:4], series, channel, mask_id)
    elif mask_type is None:
        return get_element_id("CSP", series, channel, mask_id)
    else:
        raise ValueError("Unknown mask type")
        # return get_element_id("UNKNOWN", series, channel, mask_id)
