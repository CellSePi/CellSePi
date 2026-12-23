import itertools
import pathlib
import time
from collections import defaultdict

import numpy as np
import pandas as pd

from backend.constants import ExportFileType, export_directory
from backend.data_util import export_dataframe
from backend.expert_mode.listener import ProgressEvent
from backend.expert_mode.module import *
from backend.expert_mode.pipeline_manager import PipelineRunningException
from backend.utils import get_nuclei_id, get_spot_id, get_cytoplasm_id


class Colocalization(Module):
    _gui_config = ModuleGuiConfig(
        "Colocalization",
        Categories.FILTERS,
        "This module colocalizes cytoplasm, nuclei and spot masks."
    )

    def __init__(self, module_id: str = None) -> None:
        super().__init__(module_id)
        self.inputs = InputPorts(
            InputPort(
                "mask_paths",
                dict,
                multi=[
                    "Cytoplasm Mask",
                    "Nuclei Mask",
                    "Spot Masks"
                ]
            ),
        )

        # self.outputs = OutputPorts(
        #     OutputPort("cytoplasm_table", pd.DataFrame),
        #     OutputPort("nuclei_table", pd.DataFrame),
        #     OutputPort("spot_table", pd.DataFrame),
        #     OutputPort("colocalization_table", pd.DataFrame),
        # )

        # timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")

        self.user_Export_Directory_Path: DirectoryPath = DirectoryPath(str(export_directory()))
        # self.user_export_file_name: str = f"fluorescence_readout_{timestamp}"
        self.user_Export_File_Type: ExportFileType = ExportFileType.EXCEL

        self.user_Cytoplasm_Mask_Channel: int = 1
        self.user_Nuclei_Mask_Channel: int = 2

        self.user_Colocalization_Radius_X_and_Y_px: int = 5
        self.user_Colocalization_Radius_Z_px: int = 1

        # timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        #
        # self.user_Export_Directory_Path: DirectoryPath = DirectoryPath(str(export_directory()))
        # self.user_Export_File_Name: str = f"fluorescence_readout_{timestamp}"
        # self.user_Export_File_Type: ExportFileType = ExportFileType.EXCEL

    def run(self):

        def get_channels(mask_paths_data):
            channels = {
                key
                for mask_paths in mask_paths_data
                for elem in mask_paths.values()
                for key in elem.keys()
            }
            return channels

        base_dir = self.get_working_directory()

        lengths = [
            len(self.inputs.mask_paths.data["Cytoplasm Mask"]),
            len(self.inputs.mask_paths.data["Nuclei Mask"]),
            len(self.inputs.mask_paths.data["Spot Masks"])
        ]
        lengths = np.array(lengths)
        lengths[0] = np.min([lengths[0], 1])  # Required to counteract issue with InputPorts
        lengths[1] = np.min([lengths[1], 1])  # Required to counteract issue with InputPorts
        if np.sum(lengths) < 2:
            raise PipelineRunningException("Value Error", "Not enough masks provided (at least 2 required).")

        has_cytoplasm = len(self.inputs.mask_paths.data["Cytoplasm Mask"]) > 0
        has_nuclei = len(self.inputs.mask_paths.data["Nuclei Mask"]) > 0
        has_spots = len(self.inputs.mask_paths.data["Spot Masks"]) > 0

        if has_cytoplasm:
            cytoplasm_mask_paths = self.inputs.mask_paths.data["Cytoplasm Mask"][-1]
            # channel_cytoplasm = get_channels([cytoplasm_mask_paths])  # Gets the first channel in cytoplasm
            channel_cytoplasm = str(self.user_Cytoplasm_Mask_Channel)
        if has_nuclei:
            nuclei_mask_paths = self.inputs.mask_paths.data["Nuclei Mask"][-1]
            # channel_nuclei = get_channels([nuclei_mask_paths])  # Gets the first channel in nuclei
            channel_nuclei = str(self.user_Nuclei_Mask_Channel)

        if has_spots:
            spot_masks_paths = self.inputs.mask_paths.data["Spot Masks"]
            masks_dict = {}
            # self.inputs.mask_paths.data["Spot Masks"] returns a list of dictionaries that maps the series names to the channels included
            # The subsequent code merges the channels from different lists into a single dictionary such that all channels for a series are treated jointly
            for spot_mask_paths in spot_masks_paths:
                for series in spot_mask_paths:
                    if series not in masks_dict:
                        masks_dict[series] = {}
                    for channel_id in spot_mask_paths[series]:
                        if channel_id in masks_dict[series]:
                            raise PipelineRunningException(
                                "ValueError",
                                f"Channel {channel_id} already present in mask paths {masks_dict[series]}."
                            )
                        masks_dict[series][channel_id] = spot_mask_paths[series][channel_id]

            spot_masks_paths = masks_dict
            # channel_spots = get_channels([spot_masks_paths])  # Gets the channels of all spot paths

        self.event_manager.notify(ProgressEvent(percent=0, process=f"Mask Operations: Starting"))

        cytoplasm_tables = []
        nuclei_tables = []
        spot_tables = []

        series_paths = cytoplasm_mask_paths if has_cytoplasm else nuclei_mask_paths if has_nuclei else spot_masks_paths
        n_series = len(series_paths)

        durations = {"Cytoplasm": [], "Nuclei": [], "Spot": []}
        for iN, series in enumerate(series_paths):
            # if iN > 0:
            #     print(f"Skipping series {iN} {series}")
            #     continue

            if self.is_cancelled():
                self.outputs.spot_table.data = None
                self.outputs.colocalization_table.data = None

                self.event_manager.notify(
                    ProgressEvent(percent=int((iN) / n_series * 100), process="Mask Opterations: Cancelled")
                )
                return

            if has_cytoplasm:
                cytoplasm_mask_path = cytoplasm_mask_paths[series][channel_cytoplasm]
                cytoplasm_mask_path = pathlib.Path(cytoplasm_mask_path)
                cytoplasm_mask = np.load(cytoplasm_mask_path, allow_pickle=True).item()

                ta = time.time()
                cur_cytoplasm_table = process_cytoplasm(
                    cytoplasm_mask,
                    series=series, channel=channel_cytoplasm
                )
                tb = time.time()
                durations["Cytoplasm"].append(tb - ta)
                cytoplasm_tables.append(cur_cytoplasm_table)

            if has_nuclei:
                nuclei_mask_path = nuclei_mask_paths[series][channel_nuclei]
                nuclei_mask_path = pathlib.Path(nuclei_mask_path)
                nuclei_mask = np.load(nuclei_mask_path, allow_pickle=True).item()
                ta = time.time()
                cur_nuclei_table = process_nuclei(
                    nuclei_mask,
                    series=series, channel=channel_nuclei,
                    cytoplasm_mask=cytoplasm_mask if has_cytoplasm else None,
                    cur_cytoplasm_table=cur_cytoplasm_table if has_cytoplasm else None
                )
                tb = time.time()
                durations["Nuclei"].append(tb - ta)
                nuclei_tables.append(cur_nuclei_table)

            if has_spots:
                spot_masks_path = [
                    pathlib.Path(spot_masks_paths[series][channel_spot])
                    for channel_spot in spot_masks_paths[series].keys()
                ]

                spot_masks = {
                    channel_id: np.load(path, allow_pickle=True).item()
                    for channel_id, path in zip(spot_masks_paths[series].keys(), spot_masks_path)
                }

                ta = time.time()
                for channel_spot, spot_mask in spot_masks.items():
                    spot_tables.append(
                        process_spots(
                            spot_mask, series, channel_spot,
                            cytoplasm_mask=cytoplasm_mask if has_cytoplasm else None,
                            nuclei_mask=nuclei_mask if has_nuclei else None,
                            cytoplasm_channel=channel_cytoplasm if has_cytoplasm else None,
                            nuclei_channel=channel_nuclei if has_nuclei else None,
                        )
                    )
                tb = time.time()
                durations["Spot"].append(tb - ta)

            self.event_manager.notify(
                ProgressEvent(
                    percent=int((iN + 1) / n_series * 100),
                    process=f"Colocalizing Series: {iN + 1}/{n_series}"
                )
            )

        for key in durations.keys():
            print(f"{key}: {np.sum(durations[key])} seconds")

        export_directory = pathlib.Path(
            self.user_Export_Directory_Path.path
        )
        export_directory.mkdir(parents=True, exist_ok=True)

        cytoplasm_table = None
        if len(cytoplasm_tables) > 0:
            cytoplasm_table = pd.concat(cytoplasm_tables, ignore_index=True)
            cytoplasm_table = cytoplasm_table.set_index("Cytoplasm ID", drop=False)

            path = export_directory / f"Cytoplasm_Table{self.user_Export_File_Type.value.extension}"
            export_dataframe(cytoplasm_table, path, self.user_Export_File_Type)

        nuclei_table = None
        if len(nuclei_tables) > 0:
            nuclei_table = pd.concat(nuclei_tables, ignore_index=True)
            nuclei_table = nuclei_table.set_index("Nucleus ID", drop=False)

            path = export_directory / f"Nuclei_Table{self.user_Export_File_Type.value.extension}"
            export_dataframe(nuclei_table, path, self.user_Export_File_Type)

        spot_table = None
        colocalization_table = None
        if has_spots:
            spot_table = pd.concat(spot_tables, ignore_index=True)
            spot_table = spot_table.set_index("Spot ID", drop=False)

            path = export_directory / f"Spot_Table{self.user_Export_File_Type.value.extension}"
            export_dataframe(spot_table, path, self.user_Export_File_Type)

            if spot_table is not None and len(spot_table["Channel"].unique()) > 1:
                ta = time.time()
                colocalization_table = colocalize_spots(
                    spot_table,
                    max_xy_radius=self.user_Colocalization_Radius_X_and_Y_px,
                    max_z_radius=self.user_Colocalization_Radius_Z_px
                )
                tb = time.time()
                print(f"Colocalization took {tb - ta} seconds")

                path = export_directory / f"Colocalization_Table{self.user_Export_File_Type.value.extension}"
                export_dataframe(colocalization_table, path, self.user_Export_File_Type)

        # self.outputs.cytoplasm_table.data = cytoplasm_table
        # self.outputs.nuclei_table.data = nuclei_table
        # self.outputs.spot_table.data = spot_table
        # self.outputs.colocalization_table.data = colocalization_table
        self.event_manager.notify(
            ProgressEvent(percent=100, process=f"Colocalization Operations: Finished\nTables exported.")
        )


def get_center(mask):
    mask = np.asarray(mask, dtype=bool)
    count = np.count_nonzero(mask)
    if count == 0:
        return None

    center = []
    for axis in range(mask.ndim):
        # Count True values at each position along this axis
        other_axes = tuple(i for i in range(mask.ndim) if i != axis)
        counts = mask.sum(axis=other_axes)
        center.append(np.dot(np.arange(mask.shape[axis]), counts) / count)

    return np.array(center)


def get_volume(mask):
    return np.sum(mask)


def get_XY_radius(mask):
    # Radius on the XY plane
    yx_mask = mask
    if mask.ndim == 3:
        yx_mask = np.max(mask, axis=0)
    return np.sqrt(np.sum(yx_mask) / np.pi)


def overlap(mask_A, mask_B):
    return np.sum(np.logical_and(mask_A, mask_B))


def process_cytoplasm(cytoplasm_mask, series, channel):
    cytoplasm_mask_raw = cytoplasm_mask["masks"]

    mask_ids = np.unique(cytoplasm_mask_raw)

    prop_dicts = []
    for mask_id in mask_ids:
        if mask_id == 0:
            # Skip Background
            continue
        c_mask = cytoplasm_mask_raw == mask_id

        cytoplasm_id = get_cytoplasm_id(series=series, channel=channel, mask_id=mask_id)

        center = get_center(c_mask)
        radius = get_XY_radius(c_mask)
        volume = get_volume(c_mask)

        prop_dict = {
            "Cytoplasm ID": cytoplasm_id,
            "Series": series,
            "Channel": channel,
            "Cytoplasm Nr": mask_id,
            "Cytoplasm X": center[-1],
            "Cytoplasm Y": center[-2],
            "Cytoplasm Z": center[-3] if len(center) == 3 else None,
            "Cytoplasm Radius": radius,
            "Cytoplasm Volume": volume,
        }
        prop_dicts.append(prop_dict)
    df = pd.DataFrame(prop_dicts)
    return df


def process_nuclei(nuclei_mask, series, channel, cytoplasm_mask=None, cur_cytoplasm_table=None):
    cytoplasm_present = cytoplasm_mask is not None
    if cytoplasm_present:
        cytoplasm_mask_raw = cytoplasm_mask["masks"]
        cytoplasm_mask_ids = np.unique(cytoplasm_mask_raw)

    nuclei_mask_raw = nuclei_mask["masks"]
    mask_ids = np.unique(nuclei_mask_raw)

    prop_dicts = []
    for mask_id in mask_ids:
        if mask_id == 0:
            # Skip Background
            continue
        n_mask = nuclei_mask_raw == mask_id

        nucleus_id = get_nuclei_id(series=series, channel=channel, mask_id=mask_id)

        center = get_center(n_mask)
        radius = get_XY_radius(n_mask)
        volume = get_volume(n_mask)

        cytoplasm_id = None
        cytoplasm_nr = None
        cytoplasm_overlap = None

        if cytoplasm_present:
            overlaps = [overlap(n_mask, c_mask_id == cytoplasm_mask_raw) for c_mask_id in cytoplasm_mask_ids]
            max_overlap_idx = np.argmax(overlaps)
            max_overlap = overlaps[max_overlap_idx]
            max_overlap_cytoplasm_id = cytoplasm_mask_ids[max_overlap_idx]
            overlap_fraction = max_overlap / volume

            if max_overlap_cytoplasm_id != 0 and overlap_fraction > 0.5:
                # f"{cytoplasm_id_prefix}-{series}-{channel}-{max_overlap_cytoplasm_id}"
                cytoplasm_id = get_cytoplasm_id(
                    series=series,
                    channel=channel,
                    mask_id=max_overlap_cytoplasm_id
                )
                # cytoplasm_nr = max_overlap_cytoplasm_id
                cytoplasm_overlap = overlap_fraction

        prop_dict = {
            "Nucleus ID": nucleus_id,
            "Series": series,
            "Channel": channel,
            "Nuclei Nr": mask_id,
            "Nuclei X": center[-1],
            "Nuclei Y": center[-2],
            "Nuclei Z": center[-3] if len(center) == 3 else None,
            "Nuclei Radius": radius,
            "Nuclei Volume": volume,
            "Cytoplasm ID": cytoplasm_id,
            # "Cytoplasm Nr": cytoplasm_nr,
            "Cytoplasm Overlap": cytoplasm_overlap,  # Fraction of the nuclei that is covered by the cytoplasm
        }
        prop_dicts.append(prop_dict)
    df = pd.DataFrame(prop_dicts)
    return df


def process_spots(spot_mask, series, channel, cytoplasm_mask=None, nuclei_mask=None,
                  cytoplasm_channel=None, nuclei_channel=None):
    spot_mask_raw = spot_mask["masks"]
    prop_dicts = []
    for mask_id in np.unique(spot_mask_raw):
        if mask_id == 0:
            continue

        s_mask = spot_mask_raw == mask_id
        center = get_center(s_mask)
        radius = get_XY_radius(s_mask)
        volume = get_volume(s_mask)

        # Identify whether the spot is inside a cytoplasm
        cytoplasm_id = None
        cytoplasm_overlap = None
        if cytoplasm_mask is not None:
            c_mask = cytoplasm_mask["masks"]
            labels, counts = np.unique(c_mask[s_mask], return_counts=True)
            max_idx = np.argmax(counts)
            if labels[max_idx] != 0 and counts[max_idx] / volume > 0.5:
                cytoplasm_id = get_cytoplasm_id(
                    series=series,
                    channel=channel,
                    mask_id=max_idx
                )
                cytoplasm_overlap = counts[max_idx] / volume

        # Identify whether the spot is inside a nucleus
        nucleus_id = None
        nucleus_overlap = None
        if nuclei_mask is not None:
            n_mask = nuclei_mask["masks"]
            labels, counts = np.unique(n_mask[s_mask], return_counts=True)
            max_idx = np.argmax(counts)
            if labels[max_idx] != 0 and counts[max_idx] / volume > 0.5:
                nucleus_id = get_nuclei_id(series=series, channel=channel, mask_id=mask_id)
                nucleus_overlap = counts[max_idx] / volume

        prop_dict = {
            "Spot ID": get_spot_id(series=series, channel=channel, mask_id=mask_id),
            "Series": series,
            "Channel": channel,
            "Spot Nr": mask_id,
            "Spot X": center[-1],
            "Spot Y": center[-2],
            "Spot Z": center[-3] if len(center) == 3 else None,
            "Spot Radius": radius,
            "Spot Volume": volume,
            "Cytoplasm ID": cytoplasm_id,
            "Cytoplasm Overlap": cytoplasm_overlap,
            "Nucleus ID": nucleus_id,
            "Nucleus Overlap": nucleus_overlap,
        }

        prop_dicts.append(prop_dict)

    df = pd.DataFrame(prop_dicts)
    return df


def colocalize_spots(spot_table, max_xy_radius=5, max_z_radius=1):
    def get_spot_center_from_table(row):
        """
        Calculate the normalized center coordinate for a spot record.

        The coordinate values are read from a table-like row and scaled into unit
        space using the configured maximum radii. Two-dimensional coordinates are
        produced when no axial coordinate is present, and three-dimensional
        coordinates are produced when an axial coordinate is available.

        Args:
            row (Mapping[str, float | int | None]): Table-like record containing the
                spot coordinate values.

        Returns:
            numpy.ndarray: Normalized spot center coordinate.
        """
        x = row["Spot X"]
        y = row["Spot Y"]
        z = row["Spot Z"]

        # Normalize to unit radius to calcualte distances in the unit space
        x = x / max_xy_radius
        y = y / max_xy_radius

        if z is None:
            return np.array([y, x])

        z = z / max_z_radius
        return np.array([z, y, x])

    colocalization_table = pd.DataFrame(spot_table)

    series = colocalization_table["Series"].unique()
    spot_channels = list(spot_table["Channel"].unique())
    assert len(spot_channels) > 1, "Spot colocalization not available for a single spot channel."

    # Loop over each series and perform colocalization
    prop_dicts = []
    for s in series:
        sub_table = spot_table[spot_table["Series"] == s]

        spots_per_channel = {
            spot_channel: sub_table[sub_table["Channel"] == spot_channel]
            for spot_channel in spot_channels
        }

        # Create all pair wise spot channel comparisons
        spot_channel_tuples = itertools.product(spot_channels, spot_channels)
        # Remove tuples covering identical or duplicated combinations
        spot_channel_tuples = [tup for tup in spot_channel_tuples if tup[0] < tup[1]]

        # Infer pairwise colocalization between spot channels
        pairs_by_id = {}
        for tup in spot_channel_tuples:

            # Calculate pairwise distances
            centers_1 = np.array(list(spots_per_channel[tup[0]].apply(get_spot_center_from_table, axis=1)))
            centers_2 = np.array(list(spots_per_channel[tup[1]].apply(get_spot_center_from_table, axis=1)))
            dist = np.linalg.norm(centers_1[:, np.newaxis, :] - centers_2[np.newaxis, :, :], axis=-1)

            # Colocalized spots adhere to the maximum radii specified by the user (normalization to radii is done in get_spot_center_from_table)
            cur_pairs = np.where(dist <= 1)

            # Rows are the individual pairs and columns are the ids
            cur_pairs = zip(
                spots_per_channel[tup[0]].iloc[cur_pairs[0]]["Spot ID"].values.tolist(),
                spots_per_channel[tup[1]].iloc[cur_pairs[1]]["Spot ID"].values.tolist()
            )
            cur_pairs = list(cur_pairs)

            pairs_by_id = defaultdict(list)

            for a, b in cur_pairs:
                pairs_by_id[a].append((a, b))
                pairs_by_id[b].append((a, b))

        # Aggregate pairs into larger colocalization information
        # The pairs span a pairwise connection graph
        # We want to extract all clusters where all nodes are connected with each other

        colocalizations = derive_full_colocalization(pairs_by_id=pairs_by_id)

        # Transform colocalization tuples into a format compatible to pandas DataFrame
        for colocal in colocalizations:
            prop_dict = {
                "Series": s,
            }
            for spot_id in colocal:
                spot_info = spot_table.loc[spot_id]
                prop_dict[f"Channel {spot_info["Channel"]}"] = spot_id

            prop_dicts.append(prop_dict)

    # Collect the information into the DataFrame colocalization_table
    # Columns specify predefined order
    columns = ["Series"] + [f"Channel {channel_id}" for channel_id in spot_channels]
    colocalization_table = pd.DataFrame(prop_dicts, columns=columns)
    return colocalization_table


def derive_full_colocalization(pairs_by_id: dict):
    """Identifies colocalized spot cliques from pairwise colocalization data.

    Models the spots as a loosely connected graph where spots are nodes and
    pairwise colocalizations are edges, then identifies all cliques within the
    graph.

    Args:
        pairs_by_id: A dictionary mapping spot IDs to all colocalization pairs
            (graph edges) in which the spot appears.
    """

    def expand_node(spot_id, path, pairs_by_id, neighborhood_set):
        """Expands the current node using depth-first search to find cliques.

        Tracks the current traversal path via the `path` variable. To ensure that
        all resulting paths form cliques, this function only expands neighbors of
        `spot_id` that are also present in `neighborhood_set`.

        Args:
            spot_id: The ID of the node (spot) to expand.
            path: A collection of spots representing the current path to the node.
            pairs_by_id: A dictionary mapping spot IDs to all colocalization pairs
                (graph edges) in which the spot appears.
            neighborhood_set: A set of neighbors common to all spots currently on
                the path.
        """

        neighborhood_set = set(neighborhood_set)
        neighbors = get_neighbors(spot_id, pairs_by_id)
        # Remove all neighbors that are not in the neighborhood set of the root node and that are already on the path
        neighbors_to_expand = [neighbor for neighbor in neighbors if
                               neighbor in neighborhood_set and neighbor not in path]
        if len(neighbors_to_expand) == 0:
            # Backtracking

            # Sort -> Permutation invariance
            # Tuple -> Required for set operation to remove doublets
            return [tuple(sorted(path + [spot_id]))]

        colocalizations = set()
        for neighbor in neighbors_to_expand:
            paths = expand_node(
                neighbor,
                path + [spot_id],
                pairs_by_id,
                neighborhood_set=neighborhood_set.intersection(neighbors)
            )
            colocalizations.update(paths)

        return colocalizations

    colocalizations = set()
    for spot_id in pairs_by_id.keys():
        neighbors = get_neighbors(spot_id, pairs_by_id)
        cur_colocalizations = expand_node(
            spot_id,
            path=[],
            pairs_by_id=pairs_by_id,
            neighborhood_set=neighbors
        )
        colocalizations.update(cur_colocalizations)
    return colocalizations


def identify_common_neighbors(spots, pairs_by_id):
    per_spot_neighbors = [set(get_neighbors(spot, pairs_by_id)) for spot in spots]

    all_neighbors = {neighbor for spot_neighbors in per_spot_neighbors for neighbor in spot_neighbors}

    common_neighbors = [
        neighbor
        for neighbor in all_neighbors
        if np.all([neighbor in spot_neighbors for spot_neighbors in per_spot_neighbors])
    ]

    return common_neighbors


def get_neighbors(spot_id, pairs_by_id):
    neighbors = []
    for s1, s2 in pairs_by_id[spot_id]:
        neigbor = s1 if s2 == spot_id else s2
        neighbors.append(neigbor)

    return neighbors
