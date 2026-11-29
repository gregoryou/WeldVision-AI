"""Exercise separate masks and compact fixed panels through the GUI."""
import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import numpy as np
import pytest
from PyQt6.QtWidgets import QApplication, QScrollArea
from PyQt6.QtCore import QSettings, Qt
from weldvision import gui
from weldvision.core import image_write


def test_group_actions_and_layout(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(gui, 'QSettings', lambda *_: QSettings(str(tmp_path/'settings.ini'), QSettings.Format.IniFormat))
    monkeypatch.setattr(gui.MainWindow, '_check_recovery', lambda self: None)
    w = gui.MainWindow()
    w.autosave_timer.stop()
    try:
        w.resize(1366, 768)
        w.show()
        app.processEvents()
        path = tmp_path/'joint.png'
        image_write(path, np.zeros((80, 100, 3), np.uint8))
        w.add_paths([str(path)])
        a = w._sample()
        w.canvas.cal_points = [[0,0],[20,0],[0,20]]
        w.canvas.known_mm = 10
        w._canvas_changed()
        w.canvas.mask[0:10,0:10] = 255
        w.canvas.roi_start, w.canvas.roi_end = (0,0), (15,15)
        w._canvas_changed()
        w.add_weld_button.click()
        b = w._sample()
        assert a.uid != b.uid
        assert not np.any(w.canvas.mask)
        assert b.calibration_matrix() == a.calibration_matrix()
        assert w.canvas.get_roi() is None
        w.canvas.roi_start, w.canvas.roi_end = (20,0), (35,15)
        w.canvas.mask[0:10,20:30] = 255
        w._canvas_changed()
        tasks, skipped = w._prepare_tasks(True, group_only=True)
        assert {t['uid'] for t in tasks} == {a.uid,b.uid}
        assert tasks[0]['roi'] != tasks[1]['roi']
        assert np.count_nonzero(a.mask()) == 100
        assert np.count_nonzero(b.mask()) == 100
        w.tabs.setCurrentWidget(w.results_tab)
        assert w.canvas.show_group_overlay
        assert np.count_nonzero(w.canvas.group_mask) == 200
        assert '50.0000' in w.group_result.text()
        w._select_id(a.uid)
        assert np.count_nonzero(w.canvas.mask) == 100
        for pane in (w.calibration_tab,w.analysis_tab,w.measurement_tab):
            assert not isinstance(pane,QScrollArea)
        assert not w.splitter.handle(1).isEnabled()
        assert not w.splitter.handle(2).isEnabled()
        assert w.tabs.tabBar().isHidden()
        assert w.step_picker.count() == w.tabs.count()
        w.show_results_table()
        assert w.results_tab.currentIndex() == 1
        assert w.results_table.rowCount() == 2
        assert w.results_table.item(1,2).text() == '25.0000'
        for widget in (w.list_widget,w.measure_table,w.geometry_panel.table,w.ai_log,w.results_table):
            assert widget.horizontalScrollBarPolicy() == Qt.ScrollBarPolicy.ScrollBarAlwaysOff
            assert widget.verticalScrollBarPolicy() == Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        for width,height in ((1366,768),(1600,900)):
            w.resize(width,height)
            for i in range(w.tabs.count()):
                w.tabs.setCurrentIndex(i)
                app.processEvents()
                assert w.width() <= width and w.height() <= height
                assert w.tabs.currentWidget().geometry().bottom() <= w.tabs.height()
                assert w.next_step.geometry().bottom() <= w.next_step.parentWidget().height()
    finally:
        w.project.dirty = False
        w.close()
        app.processEvents()
