import json
import sys
import os
import time
import util
import multiprocessing
from multiprocessing import Queue

import contextily as cx
import pandas as pd
import numpy as np

from PySide6.QtWidgets import QListWidgetItem, QProgressDialog
from PySide6.QtCore import QTimer
from matplotlib.backends.backend_qtagg import FigureCanvas
from matplotlib.figure import Figure
from matplotlib.backends.backend_qtagg import NavigationToolbar2QT as NavigationToolbar
import matplotlib.colors as colors
from matplotlib.colors import TwoSlopeNorm

from figure_wrapper import SlippyMapNavigationToolbar
from TreeWidget import TreeUtil
from fft_window import FFTWindow
from file_io.project_io import ProjectIO
from file_io.tiff_io import WriteMag, Bathymetry
from file_io.txt_io import WriteMagCSV, ReadMagCSV
from timeseries_window import TimeSeriesWindow
from ui_elements.ui_main_window import Ui_MainWindow
from util.data_manipulation import DataManipulator
from util.gridding import grid, clip_grid
from util.filter import running_mean_uniform_filter1d, sobel
from ui_elements.dialogs import *
from util.time_series_module import TimeSeriesManipulator
from window_manager import WindowManager
from worker import Worker, PWorker


class MainWindow(QMainWindow):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.project = None

        self.ui = Ui_MainWindow()
        self.ui.setupUi(self)

        self.project_name = self.windowTitle()

        self.ui.actionNew_Project.triggered.connect(self.create_new_project)
        self.ui.actionRename_Project.triggered.connect(self.rename_project)
        self.ui.actionOpen_Project.triggered.connect(self.open_project)
        self.ui.actionSave_Project.triggered.connect(self.save_project)
        self.ui.actionFrom_BOB_CSV.triggered.connect(self.select_BOB_CSV)
        self.ui.actionFrom_Sealink_Folder.triggered.connect(self.select_SeaLINKFolder)
        self.ui.actionFrom_Custom_CSV.triggered.connect(self.select_custom_CSV)
        self.ui.actionFrom_SENSYS_CSV.triggered.connect(self.select_SENSYS_CSV)
        self.ui.actionDraw1D.triggered.connect(self.wrapper_1d_selected)

        self.ui.actionDrawSelect.triggered.connect(self.draw_selection)
        self.ui.actionRemoveOutlier.triggered.connect(self.remove_outlier)

        self.ui.actioncalcResiduals.triggered.connect(self.calc_residuals)

        self.ui.actionCSV.triggered.connect(self.write_to_csv)

        self.ui.actionGeoTiff.triggered.connect(self.write_to_geotiff)

        self.ui.action_spawn_FFTWindow.triggered.connect(self.spawn_fft_window)
        self.ui.action_spawn_TimeSeriesWindow.triggered.connect(self.spawn_timeseries_window)

        self.ui.actionanomalyDetection.triggered.connect(self.detect_anomalies)

        self.mapping_2D_canvas = FigureCanvas(Figure(constrained_layout=True))
        self.mapping_2D_canvas.setFocusPolicy(Qt.StrongFocus)
        self.mapping_2D_canvas.setFocus()

        self.ui.verticalLayout2DMappingCanvas.addWidget(SlippyMapNavigationToolbar(self.mapping_2D_canvas, self, ))
        self.ui.verticalLayout2DMappingCanvas.addWidget(self.mapping_2D_canvas)
        self.mapping_2D_ax = self.mapping_2D_canvas.figure.subplots()
        self.cbar = None
        self.contourfplot = None

        self.time_series_canvas = FigureCanvas(Figure(constrained_layout=True))
        self.time_series_canvas.setMinimumHeight(150)
        self.ui.verticalLayoutTimeSeriesCanvas.addWidget(NavigationToolbar(self.time_series_canvas))
        self.ui.verticalLayoutTimeSeriesCanvas.addWidget(self.time_series_canvas)
        self.time_series_ax = self.time_series_canvas.figure.subplots()

        self.time_series_canvas_res = FigureCanvas(Figure(constrained_layout=True))
        self.time_series_canvas_res.setMinimumHeight(150)
        self.ui.verticalLayoutTimeSeriesCanvas_2.addWidget(NavigationToolbar(self.time_series_canvas_res))
        self.ui.verticalLayoutTimeSeriesCanvas_2.addWidget(self.time_series_canvas_res)
        self.time_series_ax_res = self.time_series_canvas_res.figure.subplots()

        self.ui.comboBox_Scale_type.currentIndexChanged.connect(self.update_scale)
        self.color_scale_type = self.ui.comboBox_Scale_type.currentText()

        self.selected_df = pd.DataFrame()
        self.TreeUtil = TreeUtil(self.ui.treeWidget, self.selected_df)
        self.ui.treeWidget.setEditTriggers(QTreeWidget.DoubleClicked | QTreeWidget.SelectedClicked)
        self.ui.treeWidget.itemChanged.connect(lambda item, column: self.update_selected_df(item, column))

        self.ui.actionExport_Survey.triggered.connect(self.TreeUtil.write_surveys_to_csv)

        firstlayer = QListWidgetItem("Context map")
        firstlayer.setCheckState(Qt.Checked)
        self.ui.layerWidget.addItem(firstlayer)

        secondlayer = QListWidgetItem("Anomaly map")
        secondlayer.setCheckState(Qt.Checked)
        self.ui.layerWidget.addItem(secondlayer)

        thirdlayer = QListWidgetItem("Anomaly annotation")
        thirdlayer.setCheckState(Qt.Unchecked)
        self.ui.layerWidget.addItem(thirdlayer)

        forthlayer = QListWidgetItem("Track Lines")
        forthlayer.setCheckState(Qt.Checked)
        self.ui.layerWidget.addItem(forthlayer)

        fifthlayer = QListWidgetItem("Clip region")
        fifthlayer.setCheckState(Qt.Unchecked)
        self.ui.layerWidget.addItem(fifthlayer)

        self.ui.layerWidget.itemChanged.connect(self.update_plot)

        self.data_manipulator = DataManipulator()
        self.data_coordinates = None
        self.track_lines = None

        self.smoothing_window_length = self.ui.spinBoxAmbientWindow.value()
        self.ambient_window_length = self.ui.spinBoxSmoothingWindow.value()
        self.eastingsSampleRate = self.ui.spinBoxEastings.value()
        self.northingsSampleRate = self.ui.spinBoxNorthings.value()
        self.tile_x = self.ui.spinBox_Tile_x.value()
        self.tile_y = self.ui.spinBox_Tile_y.value()
        self.tile_pad = self.ui.spinBox_Padding.value()

        self.ui.spinBoxAmbientWindow.valueChanged.connect(self.ambient_changed)
        self.ui.spinBoxSmoothingWindow.valueChanged.connect(self.smoothing_changed)
        self.ui.spinBoxEastings.valueChanged.connect(self.eastings_changed)
        self.ui.spinBoxNorthings.valueChanged.connect(self.northings_changed)
        self.ui.spinBox_Tile_x.valueChanged.connect(self.tile_x_changed)
        self.ui.spinBox_Tile_y.valueChanged.connect(self.tile_y_changed)
        self.ui.spinBox_Padding.valueChanged.connect(self.padding_changed)

        self.ui.comboBox_layerSelect.currentIndexChanged.connect(self.update_plot)

        self.readCSV = ReadMagCSV()
        self.writeCSV = WriteMagCSV()
        self.tiffWriter = WriteMag()

        self.ProjectIO = ProjectIO()

        self.bath_IO = Bathymetry()
        self.threadpool = QThreadPool()

        self.grid_queue = Queue()
        self.progress_queue = Queue()
        self.grid_queue_layers = Queue()

        self.depth_layers_grid_list = []

    def create_progress_dialog(self):

        self.progress_dialog = QProgressDialog(
            "Preparing residual map",
            None,  # No cancel button
            0,
            100,
            self
        )
        self.progress_dialog.setWindowTitle("Gridding")
        self.progress_dialog.setWindowModality(Qt.WindowModality.ApplicationModal)
        self.progress_dialog.setMinimumDuration(0)
        self.progress_dialog.setAutoClose(False)
        self.progress_dialog.setAutoReset(False)
        self.progress_dialog.setValue(0)
        self.progress_dialog.show()

    def spawn_fft_window(self):
        WindowManager.open_or_focus_window(self,
                                           "fft_window",
                                           FFTWindow,
                                           self.ui.action_spawn_FFTWindow)

    def spawn_timeseries_window(self):
        WindowManager.open_or_focus_window(self,
                                           "time_series_window",
                                           TimeSeriesWindow,
                                           self.ui.action_spawn_TimeSeriesWindow)

    def update_scale(self):
        self.color_scale_type = self.ui.comboBox_Scale_type.currentText()
        if self.grid_x is not None:
            self.update_plot()

    def detect_anomalies(self):
        magnitude = sobel(self.grid_z)
        threshold = np.percentile(magnitude, self.ui.doubleSpinBoxSobel.value() * 100)  # or fixed value
        mask = magnitude >= threshold

        y_indices, x_indices = np.where(mask)

        self.x_coords_anomalies = self.grid_x[y_indices, x_indices]
        self.y_coords_anomalies = self.grid_y[y_indices, x_indices]
        self.update_plot()

    def write_to_csv(self):
        filename, _ = QFileDialog.getSaveFileName(
            self,
            "Save as text",
            "",
            ".csv (*.csv);;All Files (*)"
        )
        if filename:
            # Ensure the filename ends with .csv
            if not filename.lower().endswith(".csv"):
                filename += ".csv"

            if hasattr(self, 'mask_clip') and self.mask_clip is not None and self.ui.layerWidget.item(
                    4).checkState() == Qt.Checked:
                clipped_grid_x, clipped_grid_y, clipped_grid_z = clip_grid(self.grid_x,
                                                                           self.grid_y,
                                                                           self.grid_z,
                                                                           self.mask_clip)
                flat_x = clipped_grid_x.ravel()
                flat_y = clipped_grid_y.ravel()
                flat_z = clipped_grid_z.ravel()

            else:
                flat_x = self.grid_x.ravel()
                flat_y = self.grid_y.ravel()
                flat_z = self.grid_z.ravel()

            df = pd.DataFrame({
                "UTM_Easting": flat_x,
                "UTM_Northing": flat_y,
                "Value": flat_z
            })

            worker = Worker(df.to_csv,
                            filename,
                            index=False)
            self.threadpool.start(worker)

    def write_to_geotiff(self):
        filename, _ = QFileDialog.getSaveFileName(
            self,
            "Save as GeoTIFF",
            "",
            "GeoTIFF files (*.tif);;All Files (*)"
        )
        if filename:
            # Ensure the filename ends with .tif
            if not filename.lower().endswith(".tif"):
                filename += ".tif"

            if hasattr(self, 'mask_clip') and self.mask_clip is not None and self.ui.layerWidget.item(
                    4).checkState() == Qt.Checked:
                clipped_grid_x, clipped_grid_y, clipped_grid_z = clip_grid(self.grid_x,
                                                                           self.grid_y,
                                                                           self.grid_z,
                                                                           self.mask_clip)
                worker = Worker(self.tiffWriter.write_to_GeoTiff,
                                filename,
                                clipped_grid_x,
                                clipped_grid_y,
                                clipped_grid_z)
                self.threadpool.start(worker)
            else:
                clipped_grid_z = np.ma.masked_invalid(self.grid_z)
                worker = Worker(self.tiffWriter.write_to_GeoTiff,
                                filename,
                                self.grid_x,
                                self.grid_y,
                                clipped_grid_z)
                self.threadpool.start(worker)

    def diurnal_correction(self):
        return 0

    def northings_changed(self):
        self.northingsSampleRate = self.ui.spinBoxNorthings.value()

    def eastings_changed(self):
        self.eastingsSampleRate = self.ui.spinBoxEastings.value()

    def ambient_changed(self):
        self.ambient_window_length = self.ui.spinBoxAmbientWindow.value()

    def smoothing_changed(self):
        self.smoothing_window_length = self.ui.spinBoxSmoothingWindow.value()

    def tile_x_changed(self):
        self.tile_x =  int(self.ui.spinBox_Tile_x.value())

    def tile_y_changed(self):
        self.tile_y =  int(self.ui.spinBox_Tile_y.value())

    def padding_changed(self):
        self.tile_pad =  int(self.ui.spinBox_Padding.value())


    def update_selected_df(self, item, column):
        print("debug1", item.name, column)
        print("debug2", item.text(0), column)
        item.name = item.text(column)  # the c++ implementation requires the column
        worker = Worker(self.TreeUtil.checked_items)
        self.threadpool.start(worker)

    def check_worker_result(self):

        # Update progress bar
        while not self.progress_queue.empty():
            progress = self.progress_queue.get()
            self.progress_dialog.setValue(progress)

        # Check worker completion
        if not self.grid_queue.empty():

            self.timer.stop()

            result = self.grid_queue.get()

            if isinstance(result, Exception):
                print("Worker failed:", result)
                self.progress_dialog.close()
                return

            self.grid_x, self.grid_y, self.grid_z = result

            self.progress_dialog.setValue(100)

            self.progress_dialog.close()

            self.update_plot()

    def draw_selection(self):
        self.TreeUtil.selected_df = self.TreeUtil.selected_df.sort_values(by='datetime')

        if not "Magnetic_Field_residual" in self.TreeUtil.selected_df:
            self.calc_residuals()

        if self.TreeUtil.selected_df.isnull().values.any():
            self.TreeUtil.selected_df.dropna(inplace=True)

            QMessageBox.warning(self, "Nan rows", "Nan rows has been removed to continue processing", )

        nth_select = int(self.ui.spinBoxTimeRate.value())
        self.data_coordinates = np.array(
            (self.TreeUtil.selected_df["UTM_Easting"].iloc[::nth_select],
             self.TreeUtil.selected_df["UTM_Northing"].iloc[::nth_select]))

        x_min = np.min(self.TreeUtil.selected_df["UTM_Easting"])
        x_max = np.max(self.TreeUtil.selected_df["UTM_Easting"])

        y_min = np.min(self.TreeUtil.selected_df["UTM_Northing"])
        y_max = np.max(self.TreeUtil.selected_df["UTM_Northing"])

        self.create_progress_dialog()

        myPworker = PWorker(util.gridding.grid,
                            self.TreeUtil.selected_df["Magnetic_Field_residual"].iloc[::nth_select],
                            self.data_coordinates,
                            x_min,
                            x_max,
                            complex(0, self.eastingsSampleRate),
                            y_max,
                            y_min,
                            complex(0, self.northingsSampleRate),
                            "linear",
                            tile_size=(self.tile_x, self.tile_y),
                            overlap = self.tile_pad,
                            result_queue=self.grid_queue,
                            progress_queue=self.progress_queue
                            )

        myPworker.start()

        self.timer = QTimer()
        self.timer.timeout.connect(self.check_worker_result)
        self.timer.start(1)

        self.depth_layers_grid_list = []

        for i in range(self.ui.comboBox_layerSelect.count() - 1, 0, -1):
            self.ui.comboBox_layerSelect.removeItem(i)
        self.ui.comboBox_layerSelect.setCurrentIndex(0)

        for i in range(self.ui.depth_layers.count()):  # 0 if no depth layers have been defined
            self.ui.comboBox_layerSelect.addItems([self.ui.depth_layers.item(i).name])
            item = self.ui.depth_layers.item(i)
            TimeSeriesManipulator.smoothing_and_residual_calculation(item.data_frame,
                                                                     self.smoothing_window_length,
                                                                     self.ambient_window_length)
            item.data_frame.dropna(inplace=True)

            data_coordinates_layers = np.array(
                (item.data_frame["UTM_Easting"].iloc[::nth_select],
                 item.data_frame["UTM_Northing"].iloc[::nth_select]))

            x_min = np.min(item.data_frame["UTM_Easting"])
            x_max = np.max(item.data_frame["UTM_Easting"])

            y_min = np.min(item.data_frame["UTM_Northing"])
            y_max = np.max(item.data_frame["UTM_Northing"])

            layer_grid_x, layer_grid_y, layer_grid_z = grid(
                item.data_frame["Magnetic_Field_residual"].iloc[::nth_select],
                data_coordinates_layers,
                x_min,
                x_max,
                complex(0, self.eastingsSampleRate),
                y_max,
                y_min,
                complex(0, self.northingsSampleRate), "linear")

            trackline = np.array(
                (item.data_frame["UTM_Easting"].iloc[::nth_select],
                 item.data_frame["UTM_Northing"].iloc[::nth_select]))

            layer_grid_dict = {"grid_x": layer_grid_x,
                               "grid_y": layer_grid_y,
                               "grid_z": layer_grid_z,
                               "trackline": trackline}

            self.depth_layers_grid_list.append(layer_grid_dict)

    def update_plot(self, ):
        clipped_grid_x = None
        clipped_grid_y = None
        clipped_grid_z = None
        track_line_x = None
        track_line_y = None
        anomalies_x = None
        anomalies_y = None

        displayed_layer_index = self.ui.comboBox_layerSelect.currentIndex()
        print("displayerindex", displayed_layer_index)
        if displayed_layer_index == 0:  # corresponds to the default, i.e. whole grid
            if hasattr(self, 'grid_x'):
                clipped_grid_x = self.grid_x
                clipped_grid_y = self.grid_y
                clipped_grid_z = np.ma.masked_invalid(self.grid_z)
                track_line_x = self.data_coordinates[0, :]
                track_line_y = self.data_coordinates[1, :]

                print("BEFORE ANNO PLOT")
                if getattr(self, "x_coords_anomalies", None) is not None:
                    print("INSIDE ANNO PLOT")
                    anomalies_x = self.x_coords_anomalies
                    anomalies_y = self.y_coords_anomalies
                    #self.anomalies = self.mapping_2D_ax.scatter(self.x_coords_anomalies, self.y_coords_anomalies, zorder=3)

                    #if self.ui.layerWidget.item(2).checkState() == Qt.Checked:
                    #    self.anomalies.set_visible(True)
                    #else:
                    #    self.anomalies.set_visible(False)



            elif hasattr(self, 'mask_clip') and self.mask_clip is not None and self.ui.layerWidget.item(
                    4).checkState() == Qt.Checked:
                clipped_grid_x, clipped_grid_y, clipped_grid_z = clip_grid(self.grid_x,
                                                                           self.grid_y,
                                                                           self.grid_z,
                                                                           self.mask_clip)

                # TODO: super unhappy with that. REFACTOR!!!
                if (
                        getattr(self, "masked_tracklines",
                                None) is not None  # Tracklines can be masked if the user clips a certain area
                        and self.ui.layerWidget.item(4).checkState() == Qt.Checked
                ):
                    track_line_x = self.masked_tracklines[0, :]
                    track_line_y = self.masked_tracklines[1, :]
                else:
                    track_line_x = self.data_coordinates[0, :]
                    track_line_y = self.data_coordinates[1, :]

        else:
            layer = self.depth_layers_grid_list[displayed_layer_index - 1]
            clipped_grid_x = layer["grid_x"]
            clipped_grid_y = layer["grid_y"]
            clipped_grid_z = np.ma.masked_invalid(layer["grid_z"])
            track_line_x = layer["trackline"][0, :]
            track_line_y = layer["trackline"][1, :]

        if clipped_grid_x is not None:
            self.plot2Dgrid(clipped_grid_x, clipped_grid_y, clipped_grid_z, track_line_x, track_line_y, anomalies_x, anomalies_y)
        else:
            QMessageBox.critical(self, "Display Error", "No data to display!", )





    def plot2Dgrid(self, grid_x, grid_y, grid_z, track_line_x, track_line_y, anomalies_x, anomalies_y):
        try:
            self.cbar.remove()
        except:
            pass

        self.mapping_2D_ax.cla()

        x_min, x_max = np.nanmin(grid_x), np.nanmax(grid_x)
        y_min, y_max = np.nanmin(grid_y), np.nanmax(grid_y)

        # Compute ranges
        x_range = x_max - x_min
        y_range = y_max - y_min

        # Apply 5% padding
        x_pad = 0.05 * x_range
        y_pad = 0.05 * y_range

        self.mapping_2D_ax.set_xlim([x_min - x_pad, x_max + x_pad])
        self.mapping_2D_ax.set_ylim([y_min - y_pad, y_max + y_pad])

        self.mapping_2D_ax.set_xlabel("Eastings [m]")
        self.mapping_2D_ax.set_ylabel("Northings [m]")

        if self.color_scale_type == "Linear scale":
            norm = TwoSlopeNorm(vmin=np.nanmin(grid_z), vcenter=0, vmax=np.nanmax(grid_z))
            self.contourfplot = self.mapping_2D_ax.pcolormesh(grid_x,
                                                              grid_y,
                                                              grid_z,
                                                              cmap='RdBu_r',
                                                              norm=norm)
        elif self.color_scale_type == "Logarithmic scale":
            self.contourfplot = self.mapping_2D_ax.pcolormesh(grid_x,
                                                              grid_y,
                                                              grid_z,
                                                              cmap='RdBu_r',
                                                              norm="symlog"
                                                              )

        cx.add_basemap(self.mapping_2D_ax,
                       crs="EPSG:32629",
                       source=cx.providers.OpenTopoMap)

        self.cbar = self.mapping_2D_canvas.figure.colorbar(self.contourfplot,
                                                           ax=self.mapping_2D_ax,
                                                           orientation="vertical")
        self.cbar.set_label(r'Res $B_0 - \bar{B}$ [nT]')

        try:
            self.track_lines.remove()
        except:
            pass

        self.track_lines = self.mapping_2D_ax.scatter(track_line_x,
                                                      track_line_y,
                                                      color="black",
                                                      s=1)
        if self.ui.layerWidget.item(3).checkState() == Qt.Checked:
            self.track_lines.set_visible(True)
        else:
            self.track_lines.set_visible(False)


        self.anomalies = self.mapping_2D_ax.scatter(anomalies_x,
                                                    anomalies_y,
                                                    marker = "+",
                                                    c = "darkorange",
                                                    zorder=3)
        if self.ui.layerWidget.item(2).checkState() == Qt.Checked:
            self.anomalies.set_visible(True)
        else:
            self.anomalies.set_visible(False)


        self.mapping_2D_canvas.draw_idle()

    def create_new_project(self):
        project_name, ok = QInputDialog.getText(self, 'Input Dialog', 'Enter project name:')
        if ok:
            self.setWindowTitle(project_name)
            self.project_name = project_name
            self.ui.treeWidget.clear()
            # self.update_selected_df(self.TreeUtil.tree.invisibleRootItem(), 0)
        return ok

    def rename_project(self):
        project_name, ok = QInputDialog.getText(self, 'Input Dialog', 'Enter project name:')
        if ok:
            self.setWindowTitle(project_name)
            self.project_name = project_name
        return ok

    def save_project(self):
        selected_folder = QFileDialog.getExistingDirectory(parent=self,
                                                           caption="Select directory to save project.",
                                                           options=QFileDialog.Option.ShowDirsOnly)
        if selected_folder:
            worker = Worker(self.ProjectIO.save_project,
                            self.TreeUtil.tree,
                            target_dir=selected_folder,
                            project_name=self.project_name
                            )
            self.threadpool.start(worker)

    def open_project(self):
        selected_project = QFileDialog.getOpenFileName(filter="All Files(*);;Text files(*.json)")
        if selected_project[0].endswith((".json")):
            print(selected_project[0])
            with open(selected_project[0], 'r') as f:
                data = json.load(f)
            self.project_name = data['name']
            self.setWindowTitle(data['name'])

            self.ui.treeWidget.clear()

            worker = Worker(self.ProjectIO.open_project,
                            data,
                            self.TreeUtil,
                            selected_project[0]
                            )
            self.threadpool.start(worker)

    def select_BOB_CSV(self):
        # if self.project != None:
        selected_survey = QFileDialog.getOpenFileName(filter="All Files(*);;Text files(*.csv *.txt)")
        if selected_survey[0].endswith((".txt", ".csv")):
            worker = Worker(self.readCSV.read_from_BOBCSV,
                            selected_survey[0],
                            delimiter=",",
                            skiprows=5,
                            project=self.TreeUtil
                            )

            self.threadpool.start(worker)
        else:
            QMessageBox.critical(self, "File IO Error", "No text file selected!", )

    def select_SeaLINKFolder(self):
        selected_folder = QFileDialog.getExistingDirectory(parent=self,
                                                           caption="Select directory",
                                                           options=QFileDialog.Option.ShowDirsOnly)

        valid_folder = False
        folder_content = os.listdir(selected_folder)
        # The raw data of acquired with Sealink is stored in CVXX_YY and a "Raw" subfolder
        if str(os.listdir(selected_folder)[0]) == "Raw":
            selected_folder = os.path.join(selected_folder, os.listdir(selected_folder)[0])
            valid_folder = True

        for file in folder_content:
            if file.endswith(".XYZ"):
                valid_folder = True
                break

        if valid_folder:
            worker = Worker(self.readCSV.read_from_SeaLINKFolderXYZ,
                            selected_folder,
                            project=self.TreeUtil,
                            )

            self.threadpool.start(worker)
        else:
            QMessageBox.critical(self, "File IO Error", r"No .XYZ or Raw folder containing them has been found!", )

    def select_custom_CSV(self):
        @Slot(dict)
        def retrieve_user_input(inputs):
            print("here", inputs)

            worker = Worker(self.readCSV.read_from_customCSV,
                            configs=inputs,
                            project=self.TreeUtil
                            )

            self.threadpool.start(worker)

        dlg = ColumnSelectDlg(self)
        dlg.data_signal.connect(retrieve_user_input)
        dlg.exec()

    def select_SENSYS_CSV(self):
        selected_survey = QFileDialog.getOpenFileName(filter="All Files(*);;Text files(*.csv *.txt)")
        if selected_survey[0].endswith((".txt", ".csv")):
            worker = Worker(self.readCSV.read_from_SENSYS_CSV,
                            selected_survey[0],
                            delimiter=",",
                            skiprows=5,
                            project=self.TreeUtil
                            )

            self.threadpool.start(worker)
        else:
            QMessageBox.critical(self, "File IO Error", "No text file selected!", )

    def calc_residuals(self):
        TimeSeriesManipulator.smoothing_and_residual_calculation(self.TreeUtil.selected_df,
                                                                 self.smoothing_window_length,
                                                                 self.ambient_window_length)

    def wrapper_1d_selected(self):
        self.TreeUtil.selected_df = self.TreeUtil.selected_df.sort_values(by='datetime')
        if not "Magnetic_Field_residual" in self.TreeUtil.selected_df:
            self.calc_residuals()

        window = getattr(self, "time_series_window", None)
        if window is not None:
            window.draw_1d_selected()

        self.draw_1d_selected()

    def draw_1d_selected(self):
        self.time_series_ax.cla()
        self.time_series_ax.plot(self.TreeUtil.selected_df["datetime"], self.TreeUtil.selected_df["Magnetic_Field"],
                                 color="black")
        self.time_series_ax.set_ylabel("Total mag field $B$ [nT]")
        self.time_series_canvas.draw_idle()

        self.time_series_ax_res.cla()
        self.time_series_ax_res.plot(self.TreeUtil.selected_df["datetime"],
                                     self.TreeUtil.selected_df["Magnetic_Field_residual"],
                                     color="black")
        self.time_series_ax_res.set_ylabel(r"Res $B_0 - \bar{B}$ [nT]")
        self.time_series_canvas_res.draw_idle()

    def remove_outlier(self):
        @Slot(list)
        def retrieve_user_input(inputs):
            try:
                max_mag, min_mag, max_long, min_long, max_lat, min_lat = [float(i) for i in inputs[:-1]]
                #max_long = -7.0
                #min_long = -9.0
                if inputs[-1] == "Remove entry":
                    worker = Worker(self.TreeUtil.dropna_outlier,
                                    max_mag, min_mag, max_long, min_long, max_lat, min_lat
                                    )
                    self.threadpool.start(worker)
                elif inputs[-1] == "Use last value":
                    worker = Worker(self.TreeUtil.ffill_outlier,
                                    max_mag, min_mag, max_long, min_long, max_lat, min_lat
                                    )
                    self.threadpool.start(worker)

                elif inputs[-1] == "Interpolate neighbours":
                    raise ("not implemented")


            except ValueError:
                QMessageBox.critical(self, "Input Error", "Please specify a valid number.", )

        dlg = RemoveOutlierDlg(self)
        dlg.data_signal.connect(retrieve_user_input)
        dlg.exec()


if __name__ == "__main__":
    pd.set_option('display.max_columns', None)
    pd.options.mode.copy_on_write = True  # becomes default in Pandas 3.0
    if getattr(sys, 'frozen', False):
        # For PyInstaller bundled app
        os.environ['PROJ_DATA'] = os.path.join(sys._MEIPASS, 'pyproj', 'proj')

    multiprocessing.freeze_support()
    app = QApplication(sys.argv)
    widget = MainWindow()
    widget.show()
    sys.exit(app.exec())
