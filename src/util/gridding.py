from queue import Queue
from scipy.interpolate import griddata
import numpy as np
import math
from numpy.typing import NDArray

def grid(scatter_data: NDArray[np.float64],
         coordinates: NDArray[np.float64],
         xwest: float,
         xeast: float,
         sample_x: complex,
         ynorth: float,
         ysouth: float,
         sample_y: complex,
         method: str ="linear",
         tile_size: tuple[int, int]=(500, 500),
         overlap: int =20,
         progress_queue: Queue[int] | None = None)-> tuple[NDArray, NDArray, NDArray]:
    """

    Creates a 2D rectangular grid and interpolates the provided scattered data onto the grid.
    The function assumes that the input coordinates are already projected onto a planar coordinate reference system.
    The function subdivides the overall grid into smaller, potentially overlapping tiles and processes them sequentially.

    Args:
        scatter_data: 1D array containing the intensity values associated with the input coordinates.
        coordinates: 2D array containing the projected (x, y) coordinates corresponding to the scatter_data values.
        xwest: Western boundary of the grid.
        xeast: Eastern boundary of the grid.
        sample_x: Grid spacing along the x-axis, specified as a complex number to define the number of grid points with grid boundaries being inclusive.
        ynorth: Northern boundary of the grid.
        ysouth: Southern boundary of the grid.
        sample_y: Grid spacing along the y-axis, specified as a complex number to define the number of grid points with grid boundaries being inclusive.
        method: Interpolation method used to estimate values at the grid points.
        tile_size: Size of the tile along the x- and y-axes
        overlap: Size of the overlap to prevent border artifacts
        progress_queue: Queue to report the number of completed tiles as a percentage (0–100)

    Returns: Tuple containing three 2D numpy arrays representing the interpolated spatial grid

    """

    grid_x, grid_y = np.mgrid[
        xwest:xeast:sample_x,
        ysouth:ynorth:sample_y
    ]

    grid_z = np.full(grid_x.shape, np.nan)

    nx, ny = grid_x.shape
    tile_x, tile_y = tile_size

    points = coordinates.T
    values = np.asarray(scatter_data)

    dx = abs(grid_x[1, 0] - grid_x[0, 0])
    dy = abs(grid_y[0, 1] - grid_y[0, 0])

    buffer_x = overlap * dx
    buffer_y = overlap * dy

    # Calculate total number of tiles
    total_tiles = (
        math.ceil(nx / tile_x) *
        math.ceil(ny / tile_y)
    )

    processed_tiles = 0

    for i in range(0, nx, tile_x):
        for j in range(0, ny, tile_y):

            i_end = min(nx, i + tile_x)
            j_end = min(ny, j + tile_y)

            xmin = grid_x[i, j] - buffer_x
            xmax = grid_x[i_end - 1, j] + buffer_x

            ymin = grid_y[i, j] - buffer_y
            ymax = grid_y[i, j_end - 1] + buffer_y

            mask = (
                (points[:, 0] >= xmin) &
                (points[:, 0] <= xmax) &
                (points[:, 1] >= ymin) &
                (points[:, 1] <= ymax)
            )

            tile_points = points[mask]
            tile_values = values[mask]

            if len(tile_points) >= 3:

                tile_grid_x = grid_x[i:i_end, j:j_end]
                tile_grid_y = grid_y[i:i_end, j:j_end]

                tile_grid_z = griddata(
                    tile_points,
                    tile_values,
                    (tile_grid_x, tile_grid_y),
                    method=method
                )

                grid_z[i:i_end, j:j_end] = tile_grid_z

            # Update progress
            processed_tiles += 1

            if progress_queue is not None:
                progress = int(
                    processed_tiles / total_tiles * 100
                )

                progress_queue.put(progress)

    return grid_x, grid_y, grid_z



def clip_grid(grid_x, grid_y, grid_z, mask_clip):
    rows, cols = np.where(mask_clip)
    rmin, rmax = rows.min(), rows.max()
    cmin, cmax = cols.min(), cols.max()

    clipped_grid_x = grid_x[rmin:rmax + 1, cmin:cmax + 1]
    clipped_grid_y = grid_y[rmin:rmax + 1, cmin:cmax + 1]
    clipped_grid_z = grid_z[rmin:rmax + 1, cmin:cmax + 1]
    mask_sub = mask_clip[rmin:rmax + 1, cmin:cmax + 1]

    clipped_grid_z = np.where(mask_sub, clipped_grid_z, np.nan)

    return clipped_grid_x, clipped_grid_y, clipped_grid_z