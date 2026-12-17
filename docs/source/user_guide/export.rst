Export
======

To export the current residual grid, select ``Export Grid`` from the drop-down menu ``File`` (see :numref:`fig:drowdown_file_export`).

.. _fig:drowdown_file_export:

.. figure:: pics/File_import_dropdown_export_crop.png
   :width: 50%

   The ``File`` drop-down menu.

The exported data depends on the state of the checkbox ``Clip region``.
If clipping is enabled, only the most recently clipped residual grid will be exported.
Otherwise, the entire residual grid will be exported.

Two export formats are currently supported:

- CSV (.csv): representing the residual grid as three columns containing the spatial coordinates (x, y) and the corresponding grid cell value.
- GeoTIFF (.tiff): A georeferenced raster format that can be imported into most GIS software for visualization, spatial analysis, and further processing.


.. note::
   Regardless of the selected export format, the entire bounding box of the residual grid is always exported.
   Grid cells without a valid value are explicitly represented by ``NaN`` (Not a Number).
