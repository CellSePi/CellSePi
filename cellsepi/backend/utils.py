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
