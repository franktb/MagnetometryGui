from scipy.interpolate import griddata
import numpy as np
import time


import numpy as np
from scipy.interpolate import griddata
import math


def grid(scatter_data,
         coordinates,
         xwest,
         xeast,
         sample_x,
         ynorth,
         ysouth,
         sample_y,
         method="linear",
         tile_size=(500, 500),
         overlap=20,
         progress_queue=None):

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