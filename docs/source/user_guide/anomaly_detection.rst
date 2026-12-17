.. _sec:AnomalyDetection:

Anomaly detection
=================

.. |search_icon| image:: ../_static/icons/search-icon.png
   :height: 1em

The search tool (|search_icon|) detects anomalies using a `Sobel filter <https://en.wikipedia.org/wiki/Sobel_operator>`_, which identifies edges by detecting changes in image intensity based on gradient magnitudes.
The resulting magnitudes are thresholded using a configurable percentile, which defaults to **0.999**.
Adjusting this parameter allows users to control the detection sensitivity and reduce false positives, such as artifacts introduced during linear interpolation.

Grid cells with gradient magnitudes exceeding the specified threshold are classified as anomalies and highlighted as orange crosses overlaid on the residual grid.
This can be toggled by selecting or deselecting the corresponding layer (see :numref:`fig:AnomalyDetection`).



.. _fig:AnomalyDetection:

.. figure:: pics/AnomalyDetection.png
   :width: 100%

   Detected anomalies highlighted as orange crosses overlaid on the residual grid.
