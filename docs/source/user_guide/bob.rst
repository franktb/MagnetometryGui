.. _sec:BobImport:

Marine Magnetics BOB
====================

Surveys acquired using the BOB acquisition software are stored in a single text file.

The BOB-importer currently relies on three assumptions regarding the structure of these files:

- A consistent number of columns: Each file must contain the same number of columns throughout. Files whose number of columns changes mid-file cannot currently be processed.
- Header: Every line of the header must start with ``/``, which allows the software to automatically determine its length.
- Required column names: Immediately following the header, the file must contain the following column names (order does not matter): ``Reading_Date,Reading_Time,Magnetic_Field,Longitude,Latitude,UTM_Easting,UTM_Northing.``

An example of a text file that satisfying all requirements is provided in `:numref:lst:BobSnippet`.


.. _lst:BobSnippet:

.. literalinclude:: data/snippetBob.txt
   :language: text
   :caption: Preview of a raw Bob CSV file.
