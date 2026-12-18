.. _sec:GridProcessing:

Anomaly grid processing
=======================


.. |draw-icon| image:: ../_static/icons/drawingIcon.png
   :height: 1em

.. |scissor-icon| image:: ../_static/icons/cut-scissor-icon.png
   :height: 1em

.. |select-icon| image:: ../_static/icons/object-select-icon.png
   :height: 1em

The next step is the creation of the anomaly map.

.. note::
   The griding process can be computationally intensive and may take some time, particularly when working with high-resolution settings.
   Higher resolutions also require more memory and may exhaust the available RAM on less powerful machines.


The processing time and quality of the resulting anomaly map can be influenced by adjusting the parameters available in :numref:`fig:controlPanelMain`.
The overall grid extent is defined by a rectangular bounding box enclosing the imported dataset.
The grid resolution can be configured independently for the eastings and northings by adjusting the corresponding spin boxes.

The grid is further subdivided into smaller tiles, whose dimensions can be adjusted using the corresponding spin boxs.
Additionally, a padding region can be defined around each tile to minimize potential border artifacts during processing.
Although a padding value of zero is technically possible, it is not recommended.

To initiate the griding process and generate the corresponding visualization, select |draw-icon|.
Once processing is complete, the initial anomaly map should look similar to :numref:`fig:initialAnomaly`.



.. _fig:controlPanelMain:

.. figure:: pics/control_panel_main.png
   :width: 50%

   The control panel to steer the analysis and visualisation.


Generally, the visualization can be interacted with using panning and zooming.
Additionally on the right-hand side of the main window, various layers such as the background map or the track lines can be enabled or disabled via the checkboxes and the scale of the anomaly can be adjusted between to be either linear and logarithmic.


.. _fig:initialAnomaly:

.. figure:: pics/InitalAnomalyMap.png
   :width: 100%

   Griding the processed time-series of ``CV_16_01``, ``CV_16_02`` and ``CV_16_04`` will interpolate an anomaly map within the convex hull of the remaining data points.
   Outliers might cause artifacts as depicted.

Spatial outlier removal
-----------------------

Outliers, such as the single point located near the coast will cause undesired artifacts as shown in :numref:`fig:initialAnomaly`.
This is due to the fact that at the moment the software interpolates the anomaly grid within the convex hull of the given data points.
Those can be removed using the the scissor tool |scissor-icon|.
Upon, activation the user can lasso-select an arbitrary set of points which will be removed.
The lasso is controlled by the user drawing a free-hand curve through left-clicking desired points on the map and subsequent closed upon deselecting |scissor-icon| again.
Similar to cleaning time series, the selection can be confirmed or discarded in a final dialogue.
This process is illustrated in :numref:`fig:lassoSelectAnomaly`.

.. _fig:lassoSelectAnomaly:

.. figure:: pics/LassoSelect.png
   :width: 100%

   Free-hand curves (red dashed line) allows selecting undesired data points to be removed.


Clipping of a region
--------------------


For a more fine selection, a polynomial select tool |select-icon| is provided.

.. _fig:polySelect:

.. figure:: pics/ClippingTool.png
   :width: 100%

   |select-icon| allows to clip a desired region using a polygon. The clipped region will be used for further processing and export.


.. _fig:clipedRegion:

.. figure:: pics/ClippedRegion.png
   :width: 100%

   A zoomed view on the clipped region using the |select-icon| as indicated in :numref:`fig:polySelect`.



Depth layer visualisation
-------------------------

If depth layers has been specified (see :ref:`sec:DepthClipping`), they can be visualized accordingly by selecting the corresponding layer in the combo box (see the red box in :numref:`fig:visDepthLayer`).

.. note::
   The default layer corresponds to all data combined, independent of the depth.

.. _fig:visDepthLayer:

.. figure:: pics/depth_layer_anomaly_grid.png
   :width: 100%

   The combobox allows for selecting a desired depth layer to be visualised.

